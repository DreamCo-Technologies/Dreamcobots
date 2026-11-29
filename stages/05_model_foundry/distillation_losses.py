"""Composable teacher/student objectives. Authorization and rollout collection are caller responsibilities."""
from __future__ import annotations
from typing import Iterable
import torch
import torch.nn.functional as F
def logits_kl_loss(student_logits:torch.Tensor,teacher_logits:torch.Tensor,*,temperature:float=2.0,attention_mask:torch.Tensor|None=None)->torch.Tensor:
    if temperature<=0 or student_logits.shape!=teacher_logits.shape: raise ValueError("positive temperature and identical teacher/student logit shapes required")
    logp=F.log_softmax(student_logits.float()/temperature,dim=-1); target=F.softmax(teacher_logits.detach().float()/temperature,dim=-1)
    per=F.kl_div(logp,target,reduction="none").sum(-1)*temperature**2
    if attention_mask is None: return per.mean()
    mask=attention_mask.to(per.dtype); return (per*mask).sum()/mask.sum().clamp_min(1)
def feature_mse_loss(student_features:Iterable[torch.Tensor],teacher_features:Iterable[torch.Tensor],*,attention_mask:torch.Tensor|None=None)->torch.Tensor:
    student,teacher=list(student_features),list(teacher_features)
    if not student or len(student)!=len(teacher): raise ValueError("matching non-empty feature layer sets required")
    losses=[]
    for s,t in zip(student,teacher):
        if s.shape!=t.shape: raise ValueError("feature tensors must be aligned to identical shapes")
        per=(s.float()-t.detach().float()).pow(2).mean(-1)
        if attention_mask is not None:
            mask=attention_mask.to(per.dtype); per=(per*mask).sum()/mask.sum().clamp_min(1)
        else: per=per.mean()
        losses.append(per)
    return torch.stack(losses).mean()
def grpo_group_advantages(rewards:torch.Tensor,*,epsilon:float=1e-6)->torch.Tensor:
    if rewards.ndim!=2 or rewards.shape[1]<2: raise ValueError("GRPO rewards must be [batch, group_size] with group_size >= 2")
    return (rewards-rewards.mean(1,keepdim=True))/rewards.std(1,keepdim=True,unbiased=False).clamp_min(epsilon)
def grpo_clipped_policy_loss(new_logprobs:torch.Tensor,old_logprobs:torch.Tensor,advantages:torch.Tensor,*,clip_range:float=.2,mask:torch.Tensor|None=None)->torch.Tensor:
    if not 0<clip_range<1 or new_logprobs.shape!=old_logprobs.shape: raise ValueError("invalid clip range or mismatched log probabilities")
    ratio=torch.exp(new_logprobs-old_logprobs.detach()); adv=advantages
    while adv.ndim<ratio.ndim: adv=adv.unsqueeze(-1)
    objective=torch.minimum(ratio*adv,ratio.clamp(1-clip_range,1+clip_range)*adv)
    if mask is not None:
        mask=mask.to(objective.dtype); return -(objective*mask).sum()/mask.sum().clamp_min(1)
    return -objective.mean()
def combined_distillation_loss(*,supervised:torch.Tensor,logits_kl:torch.Tensor|None=None,feature_mse:torch.Tensor|None=None,policy:torch.Tensor|None=None,kl_weight:float=1.,feature_weight:float=0.,policy_weight:float=0.):
    return supervised+kl_weight*(logits_kl if logits_kl is not None else 0)+feature_weight*(feature_mse if feature_mse is not None else 0)+policy_weight*(policy if policy is not None else 0)
