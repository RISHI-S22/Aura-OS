class EmergencyStop:
    """Global safety circuit-breaker that immediately halts live OS and browser actuation."""

    _halted: bool = False

    @classmethod
    def trigger(cls) -> None:
        cls._halted = True

    @classmethod
    def reset(cls) -> None:
        cls._halted = False

    @classmethod
    def is_halted(cls) -> bool:
        return cls._halted
