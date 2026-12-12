"""Player-bound character progression over a trusted GameSession.

XP and breakthrough outcomes are explicit inputs. This adapter does not award XP,
infer training quality, or decide whether a breakthrough succeeded.
"""
from app.domain.models import GameState
from app.services.character_progression import (
    apply_core_stat_xp,
    apply_hp_recovery,
    apply_mp_recovery,
    apply_martial_art_mastery_xp,
    advance_cultivation_substage,
    resolve_character_realm_breakthrough,
)
from app.services.session import GameSession


class PlayerProgressionActions:
    """Apply already-authorized progression only to the active session player."""

    def __init__(self, session: GameSession) -> None:
        if not isinstance(session, GameSession):
            raise TypeError("session must be a trusted GameSession")
        self._session = session

    def _apply_player(self, transition, *, expected_world_tick: int | None = None) -> GameState:
        def apply_to_state(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            updated_player = transition(state.player)
            return state.model_copy(update={"player": updated_player})

        return self._session.apply(
            apply_to_state,
            expected_world_tick=expected_world_tick,
        )

    def apply_core_stat_xp(
        self,
        stat_name: str,
        gained_xp: int,
        *,
        permanent_enhancement_confirmed: bool = False,
        expected_world_tick: int | None = None,
    ) -> GameState:
        return self._apply_player(
            lambda player: apply_core_stat_xp(
                player,
                stat_name=stat_name,
                gained_xp=gained_xp,
                permanent_enhancement_confirmed=permanent_enhancement_confirmed,
            ),
            expected_world_tick=expected_world_tick,
        )

    def apply_insight_xp(
        self,
        area: str,
        gained_xp: int,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        from app.services.character_development import apply_insight_xp
        return self._apply_player(
            lambda player: apply_insight_xp(player, area=area, gained_xp=gained_xp),
            expected_world_tick=expected_world_tick,
        )

    def apply_meridian_dantian_xp(
        self,
        channel: str,
        gained_xp: int,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        from app.services.character_development import apply_meridian_dantian_xp
        return self._apply_player(
            lambda player: apply_meridian_dantian_xp(player, channel=channel, gained_xp=gained_xp),
            expected_world_tick=expected_world_tick,
        )

    def apply_martial_art_mastery_xp(
        self,
        martial_art_id: str,
        gained_xp: int,
        *,
        technique_id: str | None = None,
        expected_world_tick: int | None = None,
    ) -> GameState:
        return self._apply_player(
            lambda player: apply_martial_art_mastery_xp(
                player,
                martial_art_id=martial_art_id,
                gained_xp=gained_xp,
                technique_id=technique_id,
            ),
            expected_world_tick=expected_world_tick,
        )

    def advance_substage(
        self,
        *,
        advancement_confirmed: bool,
        constitution_bonus: int,
        permanent_hp_bonus: int,
        expected_world_tick: int | None = None,
    ) -> GameState:
        return self._apply_player(
            lambda player: advance_cultivation_substage(
                player,
                advancement_confirmed=advancement_confirmed,
                constitution_bonus=constitution_bonus,
                permanent_hp_bonus=permanent_hp_bonus,
            ),
            expected_world_tick=expected_world_tick,
        )

    def resolve_major_breakthrough(
        self,
        *,
        breakthrough_basis_confirmed: bool,
        succeeded: bool,
        constitution_bonus: int,
        permanent_hp_bonus: int,
        expected_world_tick: int | None = None,
    ) -> GameState:
        return self._apply_player(
            lambda player: resolve_character_realm_breakthrough(
                player,
                breakthrough_basis_confirmed=breakthrough_basis_confirmed,
                succeeded=succeeded,
                constitution_bonus=constitution_bonus,
                permanent_hp_bonus=permanent_hp_bonus,
            ),
            expected_world_tick=expected_world_tick,
        )


    def recover(
        self,
        activity: str,
        elapsed_shijin: int,
        *,
        expected_world_tick: int | None = None,
    ) -> GameState:
        """Apply canonical rest/sleep/meditation recovery with one world-time transition.

        Rest and sleep recover HP and use the general-rest MP rate. Focused
        meditation recovers MP only. Injuries and status conditions are never
        treated by this action.
        """
        recovery_modes = {
            "rest": ("rest", "rest"),
            "sleep": ("sleep", "rest"),
            "meditation": (None, "meditation"),
        }
        if activity not in recovery_modes:
            raise ValueError("activity must be rest, sleep, or meditation")
        hp_activity, mp_activity = recovery_modes[activity]

        def apply_recovery(state: GameState) -> GameState:
            if state.player is None:
                raise ValueError("player character has not been created")
            player_id = state.player.character_id
            if any(
                encounter.status == "진행중" and player_id in encounter.participant_ids
                for encounter in state.combat_encounters
            ):
                raise ValueError("recovery cannot be performed during active combat")
            player = state.player
            if player.max_hp is None or player.max_mp is None:
                raise ValueError("known maximum HP and MP are required for recovery")
            if hp_activity is not None:
                player = apply_hp_recovery(
                    player,
                    max_hp=player.max_hp,
                    activity=hp_activity,
                    duration_shijin=elapsed_shijin,
                )
            player = apply_mp_recovery(
                player,
                max_mp=player.max_mp,
                activity=mp_activity,
                duration_shijin=elapsed_shijin,
            )
            return state.model_copy(update={"player": player})

        return self._session.advance_time_with_action(
            elapsed_shijin,
            apply_recovery,
            expected_world_tick=expected_world_tick,
        )


__all__ = ["PlayerProgressionActions"]
