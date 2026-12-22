class BusinessError(Exception):
    """A rule of the domain was broken (out of stock, invalid transition...). Maps to an HTTP error."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(BusinessError):
    def __init__(self, message: str = "Không tìm thấy"):
        super().__init__(message, 404)
