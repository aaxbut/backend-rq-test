from enum import StrEnum


class SystemStatus(StrEnum):
    PENDING = 'PENDING'
    BROKEN = 'BROKEN'
    ACTUAL = 'ACTUAL'
    SUSPENDED = 'SUSPENDED'
    OFF_SALE = 'OFF_SALE'
