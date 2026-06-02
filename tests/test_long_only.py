from datetime import datetime
import unittest

from core.position import Position, PositionSide


class LongOnlyTest(unittest.TestCase):
    def test_position_rejects_non_long_side(self) -> None:
        with self.assertRaisesRegex(ValueError, "only LONG"):
            Position(
                position_id="p1",
                symbol="ETHUSDC",
                side="SHORT",
                entry_time=datetime(2026, 5, 23),
                entry_price=100.0,
                quantity=1.0,
                stake_usdt_or_usdc=100.0,
                fees_paid=0.1,
                slippage_paid=0.0,
            )

    def test_position_accepts_long_side(self) -> None:
        position = Position(
            position_id="p1",
            symbol="ETHUSDC",
            side=PositionSide.LONG,
            entry_time=datetime(2026, 5, 23),
            entry_price=100.0,
            quantity=1.0,
            stake_usdt_or_usdc=100.0,
            fees_paid=0.1,
            slippage_paid=0.0,
        )
        self.assertIs(position.side, PositionSide.LONG)
