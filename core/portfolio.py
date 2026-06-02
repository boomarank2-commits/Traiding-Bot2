from dataclasses import dataclass, field

from core.position import Position, PositionStatus


@dataclass
class Portfolio:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)

    @property
    def open_positions(self) -> list[Position]:
        return [p for p in self.positions.values() if p.status is PositionStatus.OPEN]

    @property
    def open_position_count(self) -> int:
        return len(self.open_positions)

    @property
    def reserved_capital(self) -> float:
        return sum(p.stake_usdt_or_usdc for p in self.open_positions)

    def can_reserve(self, amount: float) -> bool:
        return 0 < amount <= self.cash

    def add_position(self, position: Position) -> None:
        total_cost = position.stake_usdt_or_usdc + position.fees_paid
        if not self.can_reserve(total_cost):
            raise ValueError("capital limit exceeded")
        self.cash -= total_cost
        self.positions[position.position_id] = position

    def close_position(self, position_id: str, exit_price: float, exit_fee: float) -> Position:
        position = self.positions[position_id]
        if position.status is PositionStatus.CLOSED:
            raise ValueError("position already closed")
        position.status = PositionStatus.CLOSED
        position.exit_price = exit_price
        position.fees_paid += exit_fee
        self.cash += exit_price * position.quantity - exit_fee
        return position
