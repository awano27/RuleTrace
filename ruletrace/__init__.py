"""RuleTrace — local meeting decision checks."""
VERSION = "0.1.1"
STATES = {"pass": 0, "fail": 1, "review": 2, "unknown": 3, "same": 4}

class Problem(ValueError):
    """Messages safe to include in a client response."""
    def __init__(self, message, state="unknown"):
        self.state = state
        super().__init__(message)
