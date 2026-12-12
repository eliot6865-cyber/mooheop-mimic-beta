"""Seed only the confirmed public NPC and faction roster for a new campaign.

No hidden stats, exact NPC schedules, quests, opportunity locations, rewards, or
prerequisites are inferred here. Those require canonical source data.
"""
from uuid import uuid4

from app.domain.models import CharacterRecord, GameState


NPC_ROSTER = (
    {
        "name": "진무양", "alias": "북두검옹", "faction_id": "murim_alliance",
        "occupation": "무림맹 원로", "location": "중원 북부",
        "reported_realm": "화경", "public_profile": "정파의 원로급 검객. 정면 승부와 검리의 정통성을 중시한다고 알려짐.",
    },
    {
        "name": "소연화", "alias": "낙화선자", "faction_id": None,
        "occupation": "독립 무인", "location": "강남",
        "reported_realm": "절정", "appearance_grade": "수려",
        "public_profile": "유연한 검법과 경공으로 유명하며 특정 문파에 얽매이지 않는 인물.",
    },
    {
        "name": "모용경", "alias": "백의산군", "faction_id": "murong_clan",
        "occupation": "모용세가 중심 인물", "location": "하북",
        "reported_realm": "초절정",
        "public_profile": "가문의 검술·병법·문무를 겸비한 세가의 중심 인물.",
    },
    {
        "name": "독고천", "alias": "혈수도객", "faction_id": None,
        "occupation": "독립 낭인", "location": "사천 일대",
        "reported_realm": "절정",
        "public_profile": "도법과 실전 경험으로 악명이 높다. 성격과 행적에 대한 평가는 엇갈림.",
    },
    {
        "name": "혜명대사", "alias": "금강선승", "faction_id": "shaolin",
        "occupation": "소림 계통 고승", "location": "중원",
        "reported_realm": "화경",
        "public_profile": "불문 무학과 계율을 중시하는 고승.",
    },
    {
        "name": "백리설", "alias": "설영검희", "faction_id": None,
        "occupation": "독립 무인", "location": "북방과 중원 북부",
        "reported_realm": "절정", "appearance_grade": "절색",
        "public_profile": "빠른 검과 추격전으로 알려진 여성 무인.",
    },
    {
        "name": "곽천뢰", "alias": "벽력창왕", "faction_id": None,
        "occupation": "군 출신 무인", "location": "변경",
        "reported_realm": "초절정",
        "public_profile": "창술과 군진 경험으로 유명하며 관부와 무림 양쪽에 인맥이 있음.",
    },
    {
        "name": "천독노인", "alias": "만독수", "faction_id": None,
        "occupation": "은거 독공가", "location": "사천",
        "reported_realm": "초절정으로 소문",
        "public_profile": "독과 의술에 정통하다는 소문. 실제 경지와 행적은 확인되지 않음.",
    },
    {
        "name": "아라한", "alias": "서역의 철승", "faction_id": None,
        "occupation": "서역 호위 무인", "location": "서역 교역로",
        "reported_realm": "절정으로 알려짐",
        "public_profile": "외가공과 호위술로 유명하며 중원 무림과 교류가 제한적.",
    },
    {
        "name": "위청란", "alias": "청란약선", "faction_id": None,
        "occupation": "의방·약방 연계 의술가", "location": "강남",
        "reported_realm": "일류로 알려짐", "appearance_grade": "수려",
        "public_profile": "의술·약학·독 감별로 명성이 높으며 무력보다 의술로 존경받음.",
    },
)

FACTION_ROSTER = {
    "shaolin": {"name": "소림 계통", "type": "문파", "base": "하남 등봉·소실산 일대", "role": "불문 무학·계율·호법"},
    "wudang": {"name": "무당 계통", "type": "문파", "base": "산남동도 무당산 일대", "role": "도가 수련·검·장·심법"},
    "huashan": {"name": "화산 계통", "type": "문파", "base": "경조·관중 동부 화산 일대", "role": "검법·내공 전승"},
    "kunlun": {"name": "곤륜 계통", "type": "문파", "base": "농우 서쪽·서역권", "role": "산악·변경 무학"},
    "qingcheng": {"name": "청성 계통", "type": "문파", "base": "검남 성도 서쪽 청성산 일대", "role": "검법·경공·산악 수련"},
    "beggars_guild": {"name": "개방", "type": "문파", "base": "장안·낙양·양주·성도 등 교통로", "role": "분타·연락망 중심의 유랑민 네트워크"},
    "tang_clan": {"name": "사천 당문", "type": "세가", "base": "검남·사천 분지 성도 동남 방면", "role": "암기·독물·기계 장치·가문 전승"},
    "murong_clan": {"name": "모용세가", "type": "세가", "base": "하북의 유력 도시권", "role": "세가·검술·문무·가문 정치"},
    "murim_alliance": {"name": "무림맹", "type": "연합체", "base": "낙양", "role": "정파 중심 협의체"},
    "hyunmyeong_cult": {"name": "현명교", "type": "비밀 조직", "base": "농우와 서역 교역로 사이 산악 거점", "role": "마교 계통의 독자 교리·정보 조직"},
    "blood_shadow_tower": {"name": "혈영루", "type": "비밀 조직", "base": "장안·낙양·양주 등 대도시 지부망", "role": "암살·추적·정보 거래"},
    "seven_star_merchant": {"name": "칠성상회", "type": "상단", "base": "장안·낙양·양주·항주·광주", "role": "물자·운송·금융·정보 거래"},
    "iron_guard_escort": {"name": "철위표국", "type": "표국", "base": "중원 주요 육상로와 강남 수운로", "role": "호송·경비·운송"},
    "baicao_valley": {"name": "백초곡", "type": "의술 조직", "base": "검남 산악 약초 산지", "role": "의술·약학·약재 연구"},
    "xuanwu_circuit": {"name": "주전충·선무군", "type": "역사 군벌·지방 권력", "base": "변주·하남", "role": "중원 동부 군사·정치 세력"},
    "hedong_circuit": {"name": "이극용·하동", "type": "역사 군벌·지방 권력", "base": "진양·태원", "role": "사타계 군사 기반"},
    "fengxiang_circuit": {"name": "이무정·봉상", "type": "역사 군벌·지방 권력", "base": "봉상", "role": "관중 서쪽 군사 세력"},
    "xichuan_circuit": {"name": "왕건·서천", "type": "역사 군벌·지방 권력", "base": "성도", "role": "검남 지역 권력"},
    "huainan_circuit": {"name": "양행밀·회남", "type": "역사 군벌·지방 권력", "base": "양주", "role": "장강 하류·회남 권력"},
    "lulong_circuit": {"name": "유인공·노룡", "type": "역사 군벌·지방 권력", "base": "유주", "role": "하북 북부 군사 권력"},
    "qian_luo": {"name": "전류·동남 연해", "type": "역사 군벌·지방 권력", "base": "항주", "role": "동남 연해 지방 권력"},
}


def initialize_canonical_world(state: GameState) -> GameState:
    """Attach confirmed public starting NPCs/factions without inventing hidden data."""
    if not isinstance(state, GameState):
        raise TypeError("state must be a validated GameState")
    if state.player is None:
        raise ValueError("player character must exist before world initialization")
    if state.npcs or state.factions or state.world_state.get("initial_world_seed"):
        raise ValueError("canonical initial world is already populated")

    npc_ids = {entry["name"]: str(uuid4()) for entry in NPC_ROSTER}
    npcs = []
    public_profiles = {}
    for entry in NPC_ROSTER:
        faction_id = entry["faction_id"]
        npc = CharacterRecord(
            character_id=npc_ids[entry["name"]],
            name=entry["name"],
            occupation=entry["occupation"],
            faction=(
                {"faction_id": faction_id, "name": FACTION_ROSTER[faction_id]["name"]}
                if faction_id else None
            ),
            location=entry["location"],
        )
        npcs.append(npc)
        public_profiles[npc.character_id] = {
            "name": entry["name"],
            "alias": entry["alias"],
            "reported_realm": entry["reported_realm"],
            "appearance_grade": entry.get("appearance_grade"),
            "public_profile": entry["public_profile"],
            "source": "docs/canon/QUICK_GUIDE.md §5.1",
        }

    factions = {
        faction_id: {**details, "source": "docs/canon/WORLD_SETTING.md §6"}
        for faction_id, details in FACTION_ROSTER.items()
    }
    factions["xuanwu_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["hedong_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["fengxiang_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["xichuan_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["huainan_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["lulong_circuit"]["source"] = "docs/canon/WORLD_SETTING.md §3"
    factions["qian_luo"]["source"] = "docs/canon/WORLD_SETTING.md §3"

    world_state = dict(state.world_state)
    world_state["initial_world_seed"] = {
        "canonical_start": "0900-01-01T23:00:00",
        "npc_count": len(npcs),
        "faction_count": len(factions),
        "npc_profiles": "public_reputation_only",
        "quests": "not_seeded_no_canonical_individual_records",
        "opportunities": "not_seeded_no_canonical_individual_records",
    }
    records_and_codex = dict(state.records_and_codex)
    records_and_codex["public_npc_profiles"] = public_profiles
    return GameState.model_validate(state.model_dump() | {
        "npcs": [npc.model_dump() for npc in npcs],
        "factions": factions,
        "world_state": world_state,
        "records_and_codex": records_and_codex,
    })


__all__ = ["FACTION_ROSTER", "NPC_ROSTER", "initialize_canonical_world"]
