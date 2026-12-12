"""Thread-safe in-memory game session with atomic validated state transitions."""

from threading import RLock
from typing import Callable

from app.domain.models import GameState, SaveRecord
from app.services.persistence import SQLiteSaveStore, restore_verified_game_state
from app.services.world_clock import advance_world_time_on_canonical_calendar
from app.services.player_views import get_player_read_model


class GameSession:
    """Serialize actions for one active game and expose isolated state snapshots.

    Durability and account authentication remain the responsibility of the
    outer application layer. A failed transition never replaces the session state.
    """

    def __init__(self, initial_state: GameState | None = None) -> None:
        self._lock = RLock()
        self._state = GameState.model_validate(
            initial_state.model_dump() if initial_state is not None else {}
        )

    def snapshot(self) -> GameState:
        with self._lock:
            return self._state.model_copy(deep=True)

    def read_player_view(self) -> dict:
        """Read a player-scoped projection from one locked, validated session state.

        The returned projection contains no mutable references to the live
        GameState. Authentication and account/session selection remain the
        responsibility of the outer application boundary.
        """
        with self._lock:
            return get_player_read_model(self._state.model_copy(deep=True))

    @staticmethod
    def _check_expected_tick(state: GameState, expected_world_tick: int | None) -> None:
        if expected_world_tick is None:
            return
        if (
            isinstance(expected_world_tick, bool)
            or not isinstance(expected_world_tick, int)
            or expected_world_tick < 0
        ):
            raise ValueError("expected_world_tick must be a non-negative integer")
        if state.world_tick_shijin != expected_world_tick:
            raise ValueError("session world clock changed; refresh the state before retrying")

    def _apply_transition(
        self,
        transition: Callable[[GameState], GameState],
        *,
        expected_world_tick: int | None,
        allow_clock_advance: bool,
    ) -> GameState:
        if not callable(transition):
            raise TypeError("transition must be callable")
        with self._lock:
            self._check_expected_tick(self._state, expected_world_tick)
            candidate = transition(self._state.model_copy(deep=True))
            if not isinstance(candidate, GameState):
                raise TypeError("game transition must return GameState")
            validated = GameState.model_validate(candidate.model_dump())
            if validated.world_tick_shijin != self._state.world_tick_shijin and not allow_clock_advance:
                raise ValueError("ordinary game actions cannot change world time; use advance_time")
            self._state = validated
            return self._state.model_copy(deep=True)

    def apply(
        self,
        transition: Callable[[GameState], GameState],
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Commit a validated game action without allowing it to bypass world-time systems."""
        return self._apply_transition(
            transition,
            expected_world_tick=expected_world_tick,
            allow_clock_advance=False,
        )

    def _apply_and_save_transition(
        self,
        transition: Callable[[GameState], GameState],
        *,
        store: SQLiteSaveStore,
        account_id: str,
        record_factory: Callable[[GameState], SaveRecord],
        expected_world_tick: int | None,
        allow_clock_advance: bool,
    ) -> GameState:
        """Persist a candidate snapshot before making it the active session state.

        The record factory receives an isolated, already validated candidate.
        Save metadata is caller-supplied; this method never claims external
        validation or promotes a save to a verified status.
        """
        if not callable(transition):
            raise TypeError("transition must be callable")
        if not isinstance(store, SQLiteSaveStore):
            raise TypeError("store must be a SQLiteSaveStore")
        if not callable(record_factory):
            raise TypeError("record_factory must be callable")
        with self._lock:
            self._check_expected_tick(self._state, expected_world_tick)
            candidate = transition(self._state.model_copy(deep=True))
            if not isinstance(candidate, GameState):
                raise TypeError("game transition must return GameState")
            validated = GameState.model_validate(candidate.model_dump())
            if (
                validated.world_tick_shijin != self._state.world_tick_shijin
                and not allow_clock_advance
            ):
                raise ValueError("ordinary game actions cannot change world time; use advance_time")
            proposed_record = record_factory(validated.model_copy(deep=True))
            if not isinstance(proposed_record, SaveRecord):
                raise TypeError("record_factory must return SaveRecord")
            persisted_record = SaveRecord.model_validate(proposed_record.model_dump())
            if persisted_record.state != validated:
                raise ValueError("save snapshot state must exactly match the candidate session state")
            if persisted_record.validation_result not in {"미검증", "미연결", "검증 대기"}:
                raise ValueError("session transition saves cannot claim an external validation result")
            # SQLite commits first. If validation or persistence fails, the live
            # in-memory session remains untouched.
            store.save(account_id, persisted_record)
            self._state = validated
            return self._state.model_copy(deep=True)

    def apply_and_save(
        self,
        transition: Callable[[GameState], GameState],
        *,
        store: SQLiteSaveStore,
        account_id: str,
        record_factory: Callable[[GameState], SaveRecord],
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Apply an ordinary action and append its exact resulting snapshot.

        This is a trusted server-side primitive. The caller must supply an
        account identity already authenticated by the application boundary.
        """
        return self._apply_and_save_transition(
            transition,
            store=store,
            account_id=account_id,
            record_factory=record_factory,
            expected_world_tick=expected_world_tick,
            allow_clock_advance=False,
        )

    def advance_time_and_save(
        self,
        elapsed_shijin: int,
        *,
        store: SQLiteSaveStore,
        account_id: str,
        record_factory: Callable[[GameState], SaveRecord],
        world_preconditions_by_tick: dict[int, dict[str, bool]] | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Advance canonical world/NPC time and persist it before activation."""
        return self._apply_and_save_transition(
            lambda state: advance_world_time_on_canonical_calendar(
                state,
                elapsed_shijin=elapsed_shijin,
                world_preconditions_by_tick=world_preconditions_by_tick or {},
            ),
            store=store,
            account_id=account_id,
            record_factory=record_factory,
            expected_world_tick=expected_world_tick,
            allow_clock_advance=True,
        )

    def advance_time(
        self,
        elapsed_shijin: int,
        *,
        world_preconditions_by_tick: dict[int, dict[str, bool]] | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Advance world/NPC systems and commit the complete result atomically."""
        return self._apply_transition(
            lambda state: advance_world_time_on_canonical_calendar(
                state,
                elapsed_shijin=elapsed_shijin,
                world_preconditions_by_tick=world_preconditions_by_tick or {},
            ),
            expected_world_tick=expected_world_tick,
            allow_clock_advance=True,
        )

    def save_snapshot(
        self,
        store: SQLiteSaveStore,
        account_id: str,
        record: SaveRecord,
    ) -> SaveRecord:
        """Persist a metadata-bearing snapshot only when it matches the locked live state."""
        if not isinstance(record, SaveRecord):
            raise TypeError("record must be a validated SaveRecord")
        with self._lock:
            validated = SaveRecord.model_validate(record.model_dump())
            if validated.state != self._state:
                raise ValueError("save snapshot state must exactly match the active session")
            store.save(account_id, validated)
            return validated.model_copy(deep=True)

    def restore_verified_save(
        self,
        store: SQLiteSaveStore,
        account_id: str,
        save_id: str,
        *,
        expected_rule_version: str,
        expected_world_version: str,
        expected_rules_hash: str,
        expected_validator_version: str | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Replace the active state only after the verified-save gate succeeds."""
        with self._lock:
            self._check_expected_tick(self._state, expected_world_tick)
            restored = restore_verified_game_state(
                store,
                account_id,
                save_id,
                expected_rule_version=expected_rule_version,
                expected_world_version=expected_world_version,
                expected_rules_hash=expected_rules_hash,
                expected_validator_version=expected_validator_version,
            )
            self._state = GameState.model_validate(restored.model_dump())
            return self._state.model_copy(deep=True)


    def restore_latest_verified_save(
        self,
        store: SQLiteSaveStore,
        account_id: str,
        *,
        expected_rule_version: str,
        expected_world_version: str,
        expected_rules_hash: str,
        expected_validator_version: str | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Activate the latest appended save only if that exact snapshot is verified.

        An unverified newest snapshot blocks automatic fallback to an older save;
        this avoids silently restoring stale progress.
        """
        with self._lock:
            self._check_expected_tick(self._state, expected_world_tick)
            latest = store.latest_save(account_id)
            if latest is None:
                raise KeyError("no save exists for this account")
            restored = restore_verified_game_state(
                store,
                account_id,
                latest.save_id,
                expected_rule_version=expected_rule_version,
                expected_world_version=expected_world_version,
                expected_rules_hash=expected_rules_hash,
                expected_validator_version=expected_validator_version,
            )
            self._state = GameState.model_validate(restored.model_dump())
            return self._state.model_copy(deep=True)


__all__ = ["GameSession"]
