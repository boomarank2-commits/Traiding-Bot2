from dataclasses import dataclass

from core.portfolio import Portfolio


@dataclass(frozen=True)
class RiskRules:
    max_open_positions: int
    max_stake_pct: float
    min_cash_after_trade: float = 0.0

    def validate_entry(self, portfolio: Portfolio, stake: float, start_capital: float) -> tuple[bool, str | None]:
        if portfolio.open_position_count >= self.max_open_positions:
            return False, "max_open_positions"
        if stake > start_capital * self.max_stake_pct:
            return False, "max_stake_pct"
        if portfolio.cash - stake < self.min_cash_after_trade:
            return False, "capital_limit"
        if not portfolio.can_reserve(stake):
            return False, "capital_limit"
        return True, None
