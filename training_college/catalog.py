"""Canonical strategy catalog for the seven progressive DreamCo colleges."""
COLLEGES = (
    {"college_id": "college_0_statistical", "name": "Classical & Statistical",
     "focus": "Non-neural baselines and sequence statistics",
     "strategies": {"higher_order_markov_ngram": "implemented", "kneser_ney_smoothing": "planned",
                    "hidden_markov_models": "planned", "tfidf_bm25": "planned", "decision_trees_gbdt": "planned"}},
    {"college_id": "college_1_foundation", "name": "Foundation & Pretraining",
     "focus": "Representation learning from scratch",
     "strategies": {"causal_language_modeling": "planned", "masked_language_modeling": "planned",
                    "span_corruption": "planned", "prefix_lm": "planned", "contrastive_infonce_clip": "planned",
                    "next_and_multi_token_prediction": "planned"}},
    {"college_id": "college_2_supervised_peft", "name": "Supervised & Parameter-Efficient",
     "focus": "Task adaptation and low-compute tuning",
     "strategies": {"full_sft": "planned", "lora": "planned", "qlora": "planned", "dora": "planned",
                    "adalora": "planned", "prefix_prompt_tuning": "planned", "ia3": "planned",
                    "mixture_of_adapters": "planned"}},
    {"college_id": "college_3_alignment", "name": "Alignment & Preference",
     "focus": "Preference optimization, safety, and behavior steering",
     "strategies": {"rlhf_ppo": "planned", "dpo": "planned", "grpo": "planned", "orpo": "planned",
                    "kto": "planned", "simpo": "planned", "constitutional_ai_rlaif": "planned"}},
    {"college_id": "college_4_distillation", "name": "Distillation & Compression",
     "focus": "Teacher-student transfer and efficient inference",
     "strategies": {"black_box_synthetic_distillation": "planned", "white_box_logit_kl_distillation": "planned",
                    "feature_hidden_state_matching": "planned", "self_distillation": "planned",
                    "quantization_aware_training": "planned", "structured_pruning": "planned"}},
    {"college_id": "college_5_autonomous_rl", "name": "Autonomous & RL Agents",
     "focus": "Environment, tool-use, and execution-guided optimization",
     "strategies": {"q_learning": "planned", "dqn": "planned", "actor_critic_a2c_a3c": "planned",
                    "sac": "planned", "mcts": "planned", "sandbox_self_play": "planned",
                    "execution_guided_verification": "planned"}},
    {"college_id": "college_6_continual", "name": "Continual & Evolutionary",
     "focus": "Lifelong learning and forgetting-resistant updates",
     "strategies": {"ewc": "planned", "experience_replay": "planned", "slerp_ties_dare_merging": "planned",
                    "evolutionary_model_merge": "planned", "federated_averaging": "planned"}},
)


def validate_catalog() -> list[str]:
    errors: list[str] = []
    if len(COLLEGES) != 7:
        errors.append("exactly seven colleges are required")
    for index, college in enumerate(COLLEGES):
        if not college.get("college_id", "").startswith(f"college_{index}_"):
            errors.append(f"college position {index} has an unexpected identity")
        if not college.get("strategies"):
            errors.append(f"{college.get('college_id')} has no strategy declarations")
        for strategy_id, status in college.get("strategies", {}).items():
            if status not in {"implemented", "planned"}:
                errors.append(f"{strategy_id} has an invalid implementation status")
    return errors
