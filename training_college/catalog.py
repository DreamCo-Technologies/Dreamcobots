"""Canonical seven-college strategy catalog and the initial 100-method portfolio."""

CLASSICAL_METHODS = (
    ("first_order_markov_chain", "First-order Markov chain", "college_0_statistical"),
    ("higher_order_markov_ngram", "Higher-order n-gram Markov chain", "college_0_statistical"),
    ("variable_order_markov_model", "Variable-order Markov model / context tree", "college_0_statistical"),
    ("hidden_markov_models", "Hidden Markov model", "college_0_statistical"),
    ("maximum_entropy_markov_model", "Maximum Entropy Markov Model", "college_0_statistical"),
    ("conditional_random_field", "Conditional Random Field", "college_0_statistical"),
    ("semi_markov_crf", "Semi-Markov Conditional Random Field", "college_0_statistical"),
    ("markov_decision_process", "Markov Decision Process", "college_5_autonomous_rl"),
    ("partially_observable_mdp", "Partially Observable Markov Decision Process", "college_5_autonomous_rl"),
    ("markov_random_field", "Markov Random Field", "college_0_statistical"),
    ("bayesian_belief_network", "Bayesian Belief Network", "college_0_statistical"),
    ("dynamic_bayesian_network", "Dynamic Bayesian Network", "college_0_statistical"),
    ("kalman_filter", "Kalman filter", "college_0_statistical"),
    ("extended_unscented_kalman_filter", "Extended and Unscented Kalman filters", "college_0_statistical"),
    ("particle_filter", "Particle filter / Sequential Monte Carlo", "college_0_statistical"),
    ("kneser_ney_smoothing", "Kneser-Ney smoothing", "college_0_statistical"),
    ("modified_kneser_ney_smoothing", "Modified Kneser-Ney smoothing", "college_0_statistical"),
    ("witten_bell_smoothing", "Witten-Bell smoothing", "college_0_statistical"),
    ("jelinek_mercer_interpolation", "Jelinek-Mercer interpolation", "college_0_statistical"),
    ("stupid_backoff", "Stupid Backoff", "college_0_statistical"),
    ("prediction_by_partial_matching", "Prediction by Partial Matching", "college_0_statistical"),
    ("context_tree_weighting", "Context Tree Weighting", "college_0_statistical"),
    ("burrows_wheeler_suffix_automaton", "Burrows-Wheeler / suffix-automaton predictor", "college_0_statistical"),
    ("lz78_lzw_dictionary_learner", "LZ78 / LZW dictionary learner", "college_0_statistical"),
    ("bpe_unigram_tokenizer", "BPE / unigram LM tokenizer", "college_0_statistical"),
    ("ordinary_least_squares_ridge", "Ordinary Least Squares / Ridge regression", "college_0_statistical"),
    ("lasso_elasticnet", "Lasso / ElasticNet regression", "college_0_statistical"),
    ("logistic_regression_maxent", "Logistic regression / maximum entropy classifier", "college_0_statistical"),
    ("multinomial_naive_bayes", "Multinomial Naive Bayes", "college_0_statistical"),
    ("gaussian_bernoulli_naive_bayes", "Gaussian / Bernoulli Naive Bayes", "college_0_statistical"),
    ("complement_naive_bayes", "Complement Naive Bayes", "college_0_statistical"),
    ("linear_svm", "Linear SVM", "college_0_statistical"),
    ("kernel_svm", "Kernel SVM (RBF / polynomial)", "college_0_statistical"),
    ("support_vector_regression", "Support Vector Regression", "college_0_statistical"),
    ("perceptron_averaged_perceptron", "Perceptron / averaged perceptron", "college_0_statistical"),
    ("passive_aggressive_classifier", "Passive-Aggressive classifier", "college_0_statistical"),
    ("sgd_linear_learner", "SGD linear learner", "college_0_statistical"),
    ("linear_discriminant_analysis", "Linear Discriminant Analysis", "college_0_statistical"),
    ("quadratic_discriminant_analysis", "Quadratic Discriminant Analysis", "college_0_statistical"),
    ("gaussian_process_regression", "Gaussian Process Regression", "college_0_statistical"),
    ("cart", "CART", "college_0_statistical"),
    ("c45_id3", "C4.5 / ID3", "college_0_statistical"),
    ("random_forest", "Random Forest", "college_0_statistical"),
    ("extra_trees", "ExtraTrees", "college_0_statistical"),
    ("gradient_boosted_decision_trees", "Gradient-Boosted Decision Trees", "college_0_statistical"),
    ("xgboost", "XGBoost", "college_0_statistical"),
    ("lightgbm", "LightGBM", "college_0_statistical"),
    ("catboost", "CatBoost", "college_0_statistical"),
    ("adaboost", "AdaBoost", "college_0_statistical"),
    ("isolation_forest", "Isolation Forest", "college_0_statistical"),
    ("ripper_rule_learner", "RIPPER", "college_0_statistical"),
    ("cn2_rule_induction", "CN2 rule induction", "college_0_statistical"),
    ("m5_model_trees", "M5 model trees", "college_0_statistical"),
    ("hoeffding_tree", "Hoeffding tree", "college_0_statistical"),
    ("mondrian_forest", "Mondrian forest", "college_0_statistical"),
    ("k_nearest_neighbors", "k-Nearest Neighbors", "college_0_statistical"),
    ("distance_weighted_knn", "Distance-weighted k-NN", "college_0_statistical"),
    ("locality_sensitive_hashing", "Locality-Sensitive Hashing", "college_0_statistical"),
    ("hnsw", "Hierarchical Navigable Small World index", "college_0_statistical"),
    ("kd_tree_ball_tree", "KD-tree / Ball-tree", "college_0_statistical"),
    ("bm25_retrieval", "BM25 retrieval", "college_0_statistical"),
    ("tfidf_cosine_similarity", "TF-IDF with cosine similarity", "college_0_statistical"),
    ("case_based_reasoning", "Case-Based Reasoning", "college_0_statistical"),
    ("learning_vector_quantization", "Learning Vector Quantization", "college_0_statistical"),
    ("loess_lowess", "LOESS / LOWESS", "college_0_statistical"),
    ("kmeans_kmeans_plus_plus", "k-Means / k-Means++", "college_0_statistical"),
    ("mini_batch_kmeans", "Mini-Batch k-Means", "college_0_statistical"),
    ("dbscan", "DBSCAN", "college_0_statistical"),
    ("hdbscan", "HDBSCAN", "college_0_statistical"),
    ("gaussian_mixture_em", "Gaussian Mixture Models with EM", "college_0_statistical"),
    ("agglomerative_clustering", "Agglomerative clustering", "college_0_statistical"),
    ("spectral_clustering", "Spectral clustering", "college_0_statistical"),
    ("latent_dirichlet_allocation", "Latent Dirichlet Allocation topic model", "college_0_statistical"),
    ("nonnegative_matrix_factorization", "Non-Negative Matrix Factorization", "college_0_statistical"),
    ("truncated_svd_lsa", "Truncated SVD / Latent Semantic Analysis", "college_0_statistical"),
    ("principal_component_analysis", "Principal Component Analysis", "college_0_statistical"),
    ("independent_component_analysis", "Independent Component Analysis", "college_0_statistical"),
    ("apriori_fp_growth", "Apriori / FP-Growth", "college_0_statistical"),
    ("epsilon_greedy_bandit", "Epsilon-greedy multi-armed bandit", "college_5_autonomous_rl"),
    ("ucb1_bandit", "UCB1 bandit", "college_5_autonomous_rl"),
    ("thompson_sampling", "Thompson sampling", "college_5_autonomous_rl"),
    ("linucb_contextual_bandit", "LinUCB contextual bandit", "college_5_autonomous_rl"),
    ("q_learning", "Tabular Q-learning", "college_5_autonomous_rl"),
    ("sarsa", "SARSA", "college_5_autonomous_rl"),
    ("dyna_q", "Dyna-Q", "college_5_autonomous_rl"),
    ("monte_carlo_control", "Monte Carlo control", "college_5_autonomous_rl"),
    ("td_lambda_eligibility_traces", "TD(lambda) with eligibility traces", "college_5_autonomous_rl"),
    ("value_policy_iteration", "Value iteration / policy iteration", "college_5_autonomous_rl"),
    ("monte_carlo_tree_search", "Monte Carlo Tree Search / UCT", "college_5_autonomous_rl"),
    ("a_star_beam_search", "A* / beam search with learned heuristic", "college_5_autonomous_rl"),
    ("echo_state_network", "Echo State Network", "college_6_continual"),
    ("liquid_state_machine", "Liquid State Machine", "college_6_continual"),
    ("hyperdimensional_computing", "Hyperdimensional computing / vector symbolic architectures", "college_0_statistical"),
    ("bloom_filter_count_min_sketch", "Bloom Filter / Count-Min Sketch", "college_0_statistical"),
    ("genetic_algorithms", "Genetic Algorithms", "college_6_continual"),
    ("genetic_programming_symbolic_regression", "Genetic Programming / symbolic regression", "college_6_continual"),
    ("cma_es", "CMA-ES", "college_6_continual"),
    ("inductive_logic_programming", "Inductive Logic Programming", "college_6_continual"),
    ("bayesian_program_synthesis_pcfg", "Bayesian program synthesis / PCFG", "college_6_continual"),
    ("active_inference", "Active Inference", "college_6_continual"),
)

RUNTIMES = ("python", "c", "rust", "swift")

COLLEGES = (
    {"college_id": "college_0_statistical", "name": "Classical & Statistical Baselines", "focus": "Count models, graphical models, linear/kernel methods, trees, retrieval, clustering and compression", "strategies": {
        "first_order_markov_chain": "planned",
        "higher_order_markov_ngram": "implemented",
        "variable_order_markov_model": "planned",
        "hidden_markov_models": "planned",
        "maximum_entropy_markov_model": "planned",
        "conditional_random_field": "planned",
        "semi_markov_crf": "planned",
        "markov_random_field": "planned",
        "bayesian_belief_network": "planned",
        "dynamic_bayesian_network": "planned",
        "kalman_filter": "planned",
        "extended_unscented_kalman_filter": "planned",
        "particle_filter": "planned",
        "kneser_ney_smoothing": "planned",
        "modified_kneser_ney_smoothing": "planned",
        "witten_bell_smoothing": "planned",
        "jelinek_mercer_interpolation": "planned",
        "stupid_backoff": "planned",
        "prediction_by_partial_matching": "planned",
        "context_tree_weighting": "planned",
        "burrows_wheeler_suffix_automaton": "planned",
        "lz78_lzw_dictionary_learner": "planned",
        "bpe_unigram_tokenizer": "planned",
        "ordinary_least_squares_ridge": "planned",
        "lasso_elasticnet": "planned",
        "logistic_regression_maxent": "planned",
        "multinomial_naive_bayes": "planned",
        "gaussian_bernoulli_naive_bayes": "planned",
        "complement_naive_bayes": "planned",
        "linear_svm": "planned",
        "kernel_svm": "planned",
        "support_vector_regression": "planned",
        "perceptron_averaged_perceptron": "planned",
        "passive_aggressive_classifier": "planned",
        "sgd_linear_learner": "planned",
        "linear_discriminant_analysis": "planned",
        "quadratic_discriminant_analysis": "planned",
        "gaussian_process_regression": "planned",
        "cart": "planned",
        "c45_id3": "planned",
        "random_forest": "planned",
        "extra_trees": "planned",
        "gradient_boosted_decision_trees": "planned",
        "xgboost": "planned",
        "lightgbm": "planned",
        "catboost": "planned",
        "adaboost": "planned",
        "isolation_forest": "planned",
        "ripper_rule_learner": "planned",
        "cn2_rule_induction": "planned",
        "m5_model_trees": "planned",
        "hoeffding_tree": "planned",
        "mondrian_forest": "planned",
        "k_nearest_neighbors": "planned",
        "distance_weighted_knn": "planned",
        "locality_sensitive_hashing": "planned",
        "hnsw": "planned",
        "kd_tree_ball_tree": "planned",
        "bm25_retrieval": "planned",
        "tfidf_cosine_similarity": "planned",
        "case_based_reasoning": "planned",
        "learning_vector_quantization": "planned",
        "loess_lowess": "planned",
        "kmeans_kmeans_plus_plus": "planned",
        "mini_batch_kmeans": "planned",
        "dbscan": "planned",
        "hdbscan": "planned",
        "gaussian_mixture_em": "planned",
        "agglomerative_clustering": "planned",
        "spectral_clustering": "planned",
        "latent_dirichlet_allocation": "planned",
        "nonnegative_matrix_factorization": "planned",
        "truncated_svd_lsa": "planned",
        "principal_component_analysis": "planned",
        "independent_component_analysis": "planned",
        "apriori_fp_growth": "planned",
        "hyperdimensional_computing": "planned",
        "bloom_filter_count_min_sketch": "planned",
        "workflow_state_markov_chain": "planned",
        "tfidf_bm25": "planned",
        "decision_trees_gbdt": "planned",
    }},
    {"college_id": "college_1_foundation", "name": "Foundation & Pretraining", "focus": "Representation learning and general-purpose pretraining", "strategies": {
        "causal_language_modeling": "planned",
        "masked_language_modeling": "planned",
        "span_corruption": "planned",
        "prefix_lm": "planned",
        "contrastive_infonce_clip": "planned",
        "multi_token_prediction": "planned",
    }},
    {"college_id": "college_2_supervised_peft", "name": "Supervised & Parameter-Efficient", "focus": "Task adaptation and parameter-efficient supervised tuning", "strategies": {
        "full_sft": "planned",
        "lora": "planned",
        "qlora": "planned",
        "dora": "implemented",
        "assistant_only_label_masking": "implemented",
        "adalora": "planned",
        "prefix_prompt_tuning": "planned",
        "ia3": "planned",
        "mixture_of_adapters": "planned",
    }},
    {"college_id": "college_3_alignment", "name": "Alignment & Preference", "focus": "Preference optimization and behavior alignment", "strategies": {
        "rlhf_ppo": "planned",
        "dpo": "planned",
        "grpo": "planned",
        "orpo": "planned",
        "kto": "planned",
        "simpo": "planned",
        "constitutional_ai_rlaif": "planned",
    }},
    {"college_id": "college_4_distillation", "name": "Distillation & Compression", "focus": "Teacher/student transfer and efficient inference", "strategies": {
        "black_box_synthetic_distillation": "planned",
        "white_box_logit_kl_distillation": "planned",
        "feature_hidden_state_matching": "planned",
        "self_distillation": "planned",
        "quantization_aware_training": "planned",
        "structured_pruning": "planned",
    }},
    {"college_id": "college_5_autonomous_rl", "name": "Autonomous & RL Agents", "focus": "Sequential decisions, tools and sandboxed interaction", "strategies": {
        "markov_decision_process": "planned",
        "partially_observable_mdp": "planned",
        "epsilon_greedy_bandit": "planned",
        "ucb1_bandit": "planned",
        "thompson_sampling": "planned",
        "linucb_contextual_bandit": "planned",
        "q_learning": "planned",
        "sarsa": "planned",
        "dyna_q": "planned",
        "monte_carlo_control": "planned",
        "td_lambda_eligibility_traces": "planned",
        "value_policy_iteration": "planned",
        "monte_carlo_tree_search": "planned",
        "a_star_beam_search": "planned",
        "dqn": "planned",
        "actor_critic_a2c_a3c": "planned",
        "sac": "planned",
        "sandbox_self_play": "planned",
        "execution_guided_verification": "planned",
    }},
    {"college_id": "college_6_continual", "name": "Continual & Evolutionary", "focus": "Lifelong learning, merging and forgetting-resistant updates", "strategies": {
        "echo_state_network": "planned",
        "liquid_state_machine": "planned",
        "genetic_algorithms": "planned",
        "genetic_programming_symbolic_regression": "planned",
        "cma_es": "planned",
        "inductive_logic_programming": "planned",
        "bayesian_program_synthesis_pcfg": "planned",
        "active_inference": "planned",
        "elastic_weight_consolidation": "planned",
        "experience_replay": "planned",
        "slerp_ties_dare_merging": "planned",
        "evolutionary_model_merge": "planned",
        "federated_averaging": "planned",
    }}
)


RUNTIME_IMPLEMENTATION_STATUS = {
    strategy_id: {runtime: "planned" for runtime in RUNTIMES}
    for strategy_id, _name, _college_id in CLASSICAL_METHODS
}
for _college in COLLEGES:
    for _strategy_id in _college["strategies"]:
        RUNTIME_IMPLEMENTATION_STATUS.setdefault(
            _strategy_id, {runtime: "planned" for runtime in RUNTIMES}
        )

# Python contains the central reference implementation; its current-main
# certification PR is still under exact-head CI. Swift has a native baseline
# whose Swift Platform CI passed on commit 9e24be960b315eaa865511ff52e42231f87c41e3.
RUNTIME_IMPLEMENTATION_STATUS["dora"].update({
    "python": "implemented_unverified", "c": "planned", "rust": "planned", "swift": "planned",
})
RUNTIME_IMPLEMENTATION_STATUS["assistant_only_label_masking"].update({
    "python": "implemented_unverified", "c": "planned", "rust": "planned", "swift": "planned",
})

RUNTIME_IMPLEMENTATION_STATUS["higher_order_markov_ngram"].update({
    "python": "implemented_unverified",
    "c": "verified",
    "rust": "verified",
    "swift": "verified",
})


def validate_catalog() -> list[str]:
    errors: list[str] = []
    if len(COLLEGES) != 7:
        errors.append("exactly seven colleges are required")
    if len(CLASSICAL_METHODS) != 100:
        errors.append("the classical/statistical portfolio must contain exactly 100 methods")
    expected = {strategy_id: college_id for strategy_id, _name, college_id in CLASSICAL_METHODS}
    if len(expected) != len(CLASSICAL_METHODS):
        errors.append("classical method IDs must be unique")
    seen: dict[str, str] = {}
    valid_runtime_statuses = {"planned", "implemented_unverified", "verified"}
    valid_statuses = {"implemented", "planned"}
    for index, college in enumerate(COLLEGES):
        college_id = college.get("college_id", "")
        if not college_id.startswith(f"college_{index}_"):
            errors.append(f"college position {index} has an unexpected identity")
        if not college.get("strategies"):
            errors.append(f"{college_id} has no strategy declarations")
        for strategy_id, status in college.get("strategies", {}).items():
            if status not in valid_statuses:
                errors.append(f"{strategy_id} has an invalid implementation status")
            if strategy_id in expected:
                if strategy_id in seen:
                    errors.append(f"classical method {strategy_id} is assigned more than once")
                seen[strategy_id] = college_id
                if expected[strategy_id] != college_id:
                    errors.append(f"classical method {strategy_id} is assigned to the wrong college")
    missing = set(expected) - set(seen)
    if missing:
        errors.append("classical methods are not assigned to a college: " + ", ".join(sorted(missing)))
    missing_runtime_rows = set(seen) | {
        strategy_id for college in COLLEGES for strategy_id in college.get("strategies", {})
    }
    for strategy_id in missing_runtime_rows:
        runtime_status = RUNTIME_IMPLEMENTATION_STATUS.get(strategy_id)
        if runtime_status is None or set(runtime_status) != set(RUNTIMES):
            errors.append(f"{strategy_id} must declare status for Python, C, Rust, and Swift")
        elif any(status not in valid_runtime_statuses for status in runtime_status.values()):
            errors.append(f"{strategy_id} has an invalid per-runtime implementation status")
    return errors
