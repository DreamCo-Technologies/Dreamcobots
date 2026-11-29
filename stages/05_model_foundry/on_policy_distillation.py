"""On-policy student rollout collection with teacher KL and GRPO optimization.

Callers must verify teacher-output rights and signed run authorization before
calling train_on_policy_step. This module never fetches data or provisions compute.
"""
from __future__ import annotations
from typing import Callable
import torch
import torch.nn.functional as F
try:
    from .distillation_losses import grpo_group_advantages, grpo_clipped_policy_loss, logits_kl_loss
except ImportError:
    from distillation_losses import grpo_group_advantages, grpo_clipped_policy_loss, logits_kl_loss


def collect_on_policy_batch(*, student, teacher, tokenizer, prompts:list[str],
                            reward_fn:Callable[[str,str],float], group_size:int=4,
                            max_new_tokens:int=128, temperature:float=1.0,
                            kl_weight:float=1.0, policy_weight:float=1.0):
    if not prompts or group_size<2 or max_new_tokens<1 or temperature<=0:
        raise ValueError("prompts, group_size >= 2, max_new_tokens and temperature are required")
    if not callable(reward_fn): raise TypeError("an approved reward/evaluator function is required")
    if any(not isinstance(prompt,str) or not prompt.strip() for prompt in prompts):
        raise ValueError("every prompt must be a non-empty string")
    device=next(student.parameters()).device
    encoded=tokenizer(prompts,padding=True,truncation=True,return_tensors="pt").to(device)
    prompt_ids=encoded["input_ids"].repeat_interleave(group_size,dim=0)
    prompt_mask=encoded["attention_mask"].repeat_interleave(group_size,dim=0)
    if tokenizer.pad_token_id is None and tokenizer.eos_token_id is None:
        raise ValueError("tokenizer must define pad_token_id or eos_token_id")
    student_was_training=student.training
    student.eval(); teacher.eval()
    with torch.no_grad():
        generated=student.generate(input_ids=prompt_ids,attention_mask=prompt_mask,
            do_sample=True,temperature=temperature,num_return_sequences=1,
            max_new_tokens=max_new_tokens,pad_token_id=(tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id),
            eos_token_id=tokenizer.eos_token_id,return_dict_in_generate=True,output_scores=True)
    sequences=generated.sequences
    completion=sequences[:,prompt_ids.shape[1]:]
    if completion.shape[1]==0 or not generated.scores: raise RuntimeError("student generated no completion tokens")
    steps=min(completion.shape[1],len(generated.scores))
    sequences=sequences[:,:prompt_ids.shape[1]+steps]
    completion=completion[:,:steps]
    old_logits=torch.stack(generated.scores[:steps],dim=1).float()
    old_logp=F.log_softmax(old_logits,dim=-1).gather(-1,completion.unsqueeze(-1)).squeeze(-1).detach()
    completion_mask=torch.ones_like(completion,dtype=torch.long)
    if tokenizer.eos_token_id is not None:
        eos=completion.eq(tokenizer.eos_token_id)
        after_eos=eos.cumsum(dim=1)>1
        completion_mask=completion_mask.masked_fill(after_eos,0)
    full_mask=torch.cat([prompt_mask,completion_mask],dim=1)
    with torch.no_grad():
        teacher_device=next(teacher.parameters()).device
        teacher_out=teacher(input_ids=sequences.to(teacher_device),attention_mask=full_mask.to(teacher_device))
    student_out=student(input_ids=sequences,attention_mask=full_mask)
    start=prompt_ids.shape[1]-1
    student_logits=student_out.logits[:,start:start+steps,:]
    teacher_logits=teacher_out.logits[:,start:start+steps,:].to(student_logits.device)
    mask=completion_mask[:,:steps]
    kl=logits_kl_loss(student_logits,teacher_logits,temperature=temperature,attention_mask=mask)
    new_logp=F.log_softmax(student_logits.float()/temperature,dim=-1).gather(-1,completion.unsqueeze(-1)).squeeze(-1)
    decoded=tokenizer.batch_decode(completion,skip_special_tokens=True)
    repeated_prompts=[prompt for prompt in prompts for _ in range(group_size)]
    reward_values=[float(reward_fn(p,r)) for p,r in zip(repeated_prompts,decoded)]
    if any(not torch.isfinite(torch.tensor(value)) for value in reward_values):
        raise ValueError("reward evaluator returned a non-finite score")
    rewards=torch.tensor(reward_values,device=device,dtype=torch.float32).view(len(prompts),group_size)
    advantages=grpo_group_advantages(rewards)
    policy=grpo_clipped_policy_loss(new_logp.view(len(prompts),group_size,steps),old_logp.view(len(prompts),group_size,steps),advantages,mask=mask.view(len(prompts),group_size,steps))
    loss=kl_weight*kl+policy_weight*policy
    student.train(student_was_training)
    return {"loss":loss,"kl_loss":kl.detach(),"grpo_policy_loss":policy.detach(),"mean_reward":rewards.mean().detach(),"responses":decoded,"rewards":rewards.detach()}


def train_on_policy_step(*, student, teacher, tokenizer, prompts, reward_fn,
                          optimizer, authorization_reference:str,
                          teacher_rights_evidence_id:str, group_size:int=4,
                          max_new_tokens:int=128, temperature:float=1.0,
                          kl_weight:float=1.0, policy_weight:float=1.0,
                          max_grad_norm:float=1.0):
    if not isinstance(authorization_reference,str) or not authorization_reference.strip() or not isinstance(teacher_rights_evidence_id,str) or not teacher_rights_evidence_id.strip():
        raise PermissionError("on-policy optimizer steps require an approved run ticket and teacher-output rights evidence reference")
    student.train(); optimizer.zero_grad(set_to_none=True)
    result=collect_on_policy_batch(student=student,teacher=teacher,tokenizer=tokenizer,
        prompts=prompts,reward_fn=reward_fn,group_size=group_size,
        max_new_tokens=max_new_tokens,temperature=temperature,
        kl_weight=kl_weight,policy_weight=policy_weight)
    result["loss"].backward()
    torch.nn.utils.clip_grad_norm_(student.parameters(),max_grad_norm)
    optimizer.step()
    return {key:value for key,value in result.items() if key not in {"loss","responses","rewards"}} | {
        "optimizer_step_completed":True,"authorization_reference_present":True,
        "teacher_rights_evidence_present":True,"responses":result["responses"],"rewards":result["rewards"]}
