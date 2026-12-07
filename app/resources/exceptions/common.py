from app.resources.strings import ALREADY_EXISTS


class AlreadyExistsError(Exception):
    def __init__(
        self,
        message: str | None = None,
        constraint_name: str | None = None,
    ) -> None:
        super().__init__(message or ALREADY_EXISTS)
        self.constraint_name = constraint_name


class NotFoundError[FKType](Exception):
    def __init__(self, *args: object, entity_id: FKType | None = None) -> None:
        super().__init__(*args)
        self.entity_id = entity_id
