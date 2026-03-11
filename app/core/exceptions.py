class DomainError(Exception):
    """Базовий клас для бізнес-помилок."""
    pass

class RecognitionFailedError(DomainError):
    pass

class BarcodeNotFoundError(DomainError):
    pass