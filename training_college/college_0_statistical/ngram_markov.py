"""CPU-friendly higher-order n-gram Markov language-model baseline."""
from __future__ import annotations
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence
from training_college.core import MetricResult, TrainerStrategy, TrainingContractError


class NGramMarkovModel:
    """Higher-order token n-gram baseline with additive smoothing.

    Separate from Buddy's first-order discrete workflow-state MarkovChain.
    """
    def __init__(self, order: int = 2, alpha: float = 0.1):
        if isinstance(order, bool) or not isinstance(order, int) or order < 1:
            raise ValueError("order must be a positive integer")
        if not math.isfinite(alpha) or alpha <= 0:
            raise ValueError("alpha must be finite and positive")
        self.order = order
        self.alpha = float(alpha)
        self.vocabulary: set[str] = {"<unk>", "</s>"}
        self.counts: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
        self.trained = False

    @staticmethod
    def tokenize(text: str) -> list[str]:
        if not isinstance(text, str):
            raise TrainingContractError("Markov baseline expects a text field")
        return text.split()

    def fit(self, token_sequences: Sequence[Sequence[str]]) -> "NGramMarkovModel":
        if not token_sequences:
            raise TrainingContractError("cannot fit an n-gram model on an empty dataset")
        self.vocabulary = {"<unk>", "</s>"}
        for sequence in token_sequences:
            self.vocabulary.update(sequence)
        self.counts = defaultdict(Counter)
        for sequence in token_sequences:
            normalized = [token if token in self.vocabulary else "<unk>" for token in sequence]
            padded = ["<s>"] * (self.order - 1) + normalized + ["</s>"]
            for index in range(self.order - 1, len(padded)):
                context = tuple(padded[max(0, index - self.order + 1):index])
                self.counts[context][padded[index]] += 1
        self.trained = True
        return self

    def token_probability(self, context: Sequence[str], token: str) -> float:
        if not self.trained:
            raise TrainingContractError("model must be trained before scoring")
        normalized_context = tuple(context[-(self.order - 1):]) if self.order > 1 else ()
        normalized_token = token if token in self.vocabulary else "<unk>"
        row = self.counts.get(normalized_context, Counter())
        denominator = sum(row.values()) + self.alpha * len(self.vocabulary)
        return (row.get(normalized_token, 0) + self.alpha) / denominator

    def perplexity(self, token_sequences: Sequence[Sequence[str]]) -> tuple[float, int]:
        if not token_sequences:
            raise TrainingContractError("cannot evaluate an empty holdout")
        negative_log_likelihood = 0.0
        token_count = 0
        for sequence in token_sequences:
            normalized = [token if token in self.vocabulary else "<unk>" for token in sequence]
            padded = ["<s>"] * (self.order - 1) + normalized + ["</s>"]
            for index in range(self.order - 1, len(padded)):
                context = padded[max(0, index - self.order + 1):index]
                negative_log_likelihood -= math.log(self.token_probability(context, padded[index]))
                token_count += 1
        if token_count == 0:
            raise TrainingContractError("holdout contains no scored tokens")
        return math.exp(negative_log_likelihood / token_count), token_count

    def export(self, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"context": list(context), "next_token_counts": dict(sorted(counts.items()))}
                for context, counts in sorted(self.counts.items())]
        payload = {"schema": "dreamco.ngram_markov_checkpoint.v1", "order": self.order,
                   "alpha": self.alpha, "vocabulary": sorted(self.vocabulary), "counts": rows}
        destination.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")


class NGramMarkovStrategy(TrainerStrategy):
    def __init__(self, order: int = 2, alpha: float = 0.1):
        super().__init__("college0.ngram_markov", "college_0_statistical", {"order": order, "alpha": alpha})
        self.model = NGramMarkovModel(order=order, alpha=alpha)

    def prepare_data(self, raw_records: Sequence[Mapping[str, Any]]) -> list[list[str]]:
        if not raw_records:
            raise TrainingContractError("training records are required")
        return [self.model.tokenize(row.get("text")) for row in raw_records]

    def train_step(self, batch: Sequence[Sequence[str]]) -> Mapping[str, float]:
        self.model.fit(batch)
        return {"tokens_processed": float(sum(len(row) for row in batch)),
                "vocabulary_size": float(len(self.model.vocabulary))}

    def evaluate(self, holdout_records: Sequence[Mapping[str, Any]], *, suite_id: str, split_id: str) -> MetricResult:
        sequences = [self.model.tokenize(row.get("text")) for row in holdout_records]
        score, count = self.model.perplexity(sequences)
        return MetricResult("perplexity", score, "minimize", suite_id, split_id, count)

    def export_checkpoint(self, destination: Path) -> Mapping[str, Any]:
        self.model.export(destination)
        return {"format": "json", "strategy_id": self.strategy_id, "order": self.model.order}
