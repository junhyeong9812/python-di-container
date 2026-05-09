class DIError(Exception):
    pass

class NotRegisteredError(DIError):
    pass

class CircularDependencyError(DIError):
    pass

class MissingTypeHintError(DIError):
    pass