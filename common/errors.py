"""Application exceptions must not leak provider messages or credentials."""
from common.contracts import ErrorCode


class TechCareError(Exception):
    def __init__(self, code: ErrorCode, hint: str):
        self.code, self.hint = code, hint
        super().__init__(f"{code.value}: {hint}")


class FeatureNotImplemented(NotImplementedError):
    def __init__(self, todo_id: str):
        self.todo_id = todo_id
        super().__init__(f"{todo_id}: feature is not implemented")
