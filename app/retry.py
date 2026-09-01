import random
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 20.0
    jitter: float = 0.25

    def delay_for(self, attempt, random_value=None):
        jitter_value = random.random() if random_value is None else random_value
        base = min(self.max_delay, self.base_delay * (2 ** max(attempt - 1, 0)))
        return base + (base * self.jitter * jitter_value)


def run_with_retry(operation, policy=None, sleeper=time.sleep, on_retry=None):
    retry_policy = policy or RetryPolicy()
    last_error = None
    for attempt in range(1, retry_policy.max_attempts + 1):
        try:
            return operation(attempt)
        except Exception as exc:
            last_error = exc
            if not getattr(exc, "retryable", False) or attempt >= retry_policy.max_attempts:
                raise
            delay = retry_policy.delay_for(attempt)
            if on_retry:
                on_retry(attempt, delay, exc)
            sleeper(delay)
    raise last_error
