"""Testable objectives for teacher/student distillation and GRPO.

These functions are building blocks for the advanced runner. They do not fetch teacher
outputs, authorize data, or launch jobs. Inputs must come from a rights-cleared signed
dataset/rollout manifest.
"""
from __future__ import annotations
from typing import Iterable
def logit_distillation_loss(student_logits, teacher_logits, *, temperature:float=2.0):
    import torch
    import torch.nn.functional as F
    if temperature<=0: raise ValueError("temperature must be positive")
    if student_logits.shape!=teacher_logits.shape: raise ValueError("teacher/student logits must have identical shapes")
    t=temperature
    return F.kl_div(F.log_softmax(student_logits.float()/t,dim=-1),
                    F.softmax(teacher_logits.detach().float()/t,dim=-1),
                    reduction="batchmean")*(t*t)
def feature_distillation_loss(student_features, teacher_features):
    import torch.nn.functional as F
    if student_features.shape[:-1]!=teacher_features.shape[:-1]: raise ValueError("feature tensors must align on batch/sequence dimensions")
    # Project student features into teacher width without training a projection here.
    width=min(student_features.shape[-1],teacher_features.shape[-1])
    s=F.normalize(student_features[...,:width].float(),dim=-1)
    t=F.normalize(teacher_features.detach()[...,:width].float(),dim=-1)
    return F.mse_loss(s,t)
def combined_distillation_loss(student_logits,teacher_logits,student_features=None,teacher_features=None,*,temperature=2.0,feature_weight=.2):
    loss=logit_distillation_loss(student_logits,teacher_logits,temperature=temperature)
    if student_features is not None or teacher_features is not None:
        if student_features is None or teacher_features is None: raise ValueError("both student and teacher features are required")
        loss=loss+feature_weight*feature_distillation_loss(student_features,teacher_features)
    return loss
def grpo_policy_loss(new_logprobs,old_logprobs,advantages,*,clip_epsilon=.2):
    import torch
    if not 0<clip_epsilon<1: raise ValueError("clip_epsilon must be between 0 and 1")
    ratio=torch.exp(new_logprobs-old_logprobs.detach())
    clipped=torch.clamp(ratio,1-clip_epsilon,1+clip_epsilon)
    return -torch.minimum(ratio*advantages,clipped*advantages).mean()
def group_relative_advantages(rewards,group_ids):
    import torch
    if len(rewards)!=len(group_ids): raise ValueError("each rollout needs a group id")
    rewards=torch.as_tensor(rewards,dtype=torch.float32)
    result=torch.zeros_like(rewards)
    for group in set(group_ids):
        idx=[i for i,g in enumerate(group_ids) if g==group]
        values=rewards[idx]; std=values.std(unbiased=False)
        result[idx]=(values-values.mean())/(std+1e-6)
    return result
