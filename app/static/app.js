(() => {
  "use strict";

  const panels = [
    ["기본 상태", "날짜·시각·연호·황제·계절·날씨·위치·경지·HP/MP·은자·상태·목표."],
    ["상세 능력치", "STR, AGI, STA, DUR, SENSE 순서로 수치·XP·효과를 조회합니다."],
    ["신체 상태", "신체 부위별 부상·심각도·효과·회복 상태를 조회합니다."],
    ["무공", "심법·공격·방어·경공, 숙련도·초식·MP·효과·습득 경위를 조회합니다."],
    ["장비", "장착/휴대 장비, 성능·효과·이력·소유권과 보유 상태를 조회합니다."],
    ["인벤토리", "돈·영약·약재·서적·상품·수량·무게·효과·사용 조건을 조회합니다."],
    ["인물 도감", "확인된 인물 정보만 신뢰도와 함께 조회하며 숨겨진 정보는 표시하지 않습니다."],
    ["무공 도감", "확인된 무공의 종류·등급·초식·장단점·습득/숙련 정보를 조회합니다."],
    ["장비 도감", "장비의 외형·재료·성능·상성·획득 경위·소유권·전승을 조회합니다."],
    ["지역 도감", "방문한 지역의 지리·기후·교통·특산·세력·인물·위험·사건을 조회합니다."],
    ["은원 도감", "은혜·빚·약속·원한·상태·위험·출처를 호감/적대와 분리해 조회합니다."],
    ["전투 기록", "라운드·주사위·HP/MP/AP·무공·피해·부상·깨달음·목격자를 조회합니다."],
    ["세력 도감", "조직·계층·구성원·전력·자산·경제·영역·정치·목표·관계를 조회합니다."],
    ["퀘스트·임무", "등급·의뢰인·목표·조건·보상·기한·적·기여도·결과를 조회합니다."],
    ["세계 현황", "확인된 날짜·시각·세력 동향·지역 사건·소문·주요 NPC 이동을 조회합니다."],
    ["대화·상호작용", "NPC 신원·관계·감정·상태·대화 이력 및 선택 가능한 상호작용을 표시합니다."],
    ["저장 UI", "저장본·백업·복원·검증 상태와 규칙/검증기 메타데이터를 표시합니다."],
    ["수련·성장", "능력치 XP·무공 수련·심법·수련 효율·깨달음·돌파·수련 기록을 조회합니다."],
    ["상점·거래", "재고·가격·품질·구매·판매·흥정·상인 재고·희귀품 경로를 조회합니다."],
    ["지도·이동", "지도·방문 여부·경로·거리·시간·이동 수단·사건·위험을 조회합니다."],
    ["명성·평판·수배", "강호 명성·별호·지역/세력/개인 평판·악명·범죄·현상금·소문을 조회합니다."],
    ["시간·일정·생활", "12시진·NPC 일정·식사·수면·휴식·목욕·체류·수련·여행·기한을 조회합니다."],
    ["전투 준비·전술", "상대 정보·환경·HP/MP·부상·장비·무공·거리·계획·정보 신뢰도를 조회합니다."],
    ["제작·연구", "제작·연구의 재료·도구·시설·조건·진행·예상 결과·실패 위험·이력을 조회합니다."],
    ["감정·관찰", "확인/추정/미확인 결과와 정보 신뢰도를 표시합니다. 실제 행동은 별도 규칙을 따릅니다."],
    ["기연·비밀 탐색", "발견한 단서·지도·소문·위험을 조회하며 미발견 비밀과 보상은 숨깁니다."],
    ["서신·연락", "발신자·수신자·발송 시각·수단·도착 시간·상태·내용을 조회합니다."],
    ["종합 기록·통계", "연대기·성장·전투·지역 방문·관계·재정·업적·세계 영향력을 조회합니다."],
    ["도움말·게임 안내", "전체 메뉴와 전투·성장·무공·지도 등 분야별 안내를 표시합니다."]
  ];

  let playerReadModel = null;
  let currentPanelIndex = 0;
  const playerDataPanel = document.getElementById("player-data-panel");
  const playerDataTitle = document.getElementById("player-data-title");
  const playerDataDescription = document.getElementById("player-data-description");
  const playerDataContent = document.getElementById("player-data-content");
  const refreshPlayerViewButton = document.getElementById("refresh-player-view");
  const advanceWorldTimeButton = document.getElementById("advance-world-time");
  const worldTimeActionResult = document.getElementById("world-time-action-result");
  const questAcceptControls = document.getElementById("quest-accept-controls");
  const questAcceptForm = document.getElementById("quest-accept-form");
  const questAcceptResult = document.getElementById("quest-accept-result");
  const questAbandonForm = document.getElementById("quest-abandon-form");
  const questAbandonResult = document.getElementById("quest-abandon-result");
  const informationShareControls = document.getElementById("information-share-controls");
  const informationShareForm = document.getElementById("information-share-form");
  const informationShareResult = document.getElementById("information-share-result");
  const playerPanelData = {
    0: ["dashboard", "현재 상태와 세계 시각"],
    1: ["character_sheet", "캐릭터 능력치·성장·수련 정보"],
    2: ["character_sheet.condition", "확인된 부상과 상태"],
    3: ["character_sheet.martial_arts", "보유 무공과 초식"],
    4: ["inventory", "보유·소유 물품"],
    5: ["inventory", "인벤토리와 물품 보유 상태"],
    6: ["known_information", "플레이어가 확인한 정보"],
    7: ["character_sheet.martial_arts", "습득한 무공 정보"],
    8: ["inventory", "확인된 장비 및 물품"],
    10: ["relationships", "플레이어가 인식한 관계"],
    11: ["combat_history", "플레이어가 참여한 전투 기록"],
    13: ["quest_journal", "플레이어가 참여한 퀘스트"],
    14: ["chronicle", "플레이어와 관련된 공개 사건 기록"],
    17: ["character_sheet.growth", "능력치·무공 성장 기록"],
    18: ["economy", "개인 화폐 및 거래 기록"],
    21: ["family_history", "확인된 가족·가문 기록"],
    26: ["opportunity_journal", "발견한 기연 및 단서"],
    28: ["chronicle", "종합 사건 연대기"]
  };
  function populateInformationShareOptions() {
    const select = document.getElementById("information-share-source");
    const previous = select.value;
    select.replaceChildren();
    for (const info of (playerReadModel?.known_information || [])) {
      const option = document.createElement("option");
      option.value = info.information_id;
      option.textContent = `${info.summary || info.information_id} · ${info.information_id}`;
      select.append(option);
    }
    if ([...select.options].some(option => option.value === previous)) select.value = previous;
    if (!select.options.length) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "전달 가능한 확인 정보가 없습니다.";
      select.append(option);
    }
    select.disabled = !(playerReadModel?.known_information || []).length;
  }

  function renderPlayerPanel(index) {
    if (!playerReadModel) return;
    const entry = playerPanelData[index];
    playerDataTitle.textContent = panels[index][0];
    questAcceptControls.hidden = index !== 13;
    document.getElementById("quest-abandon-controls").hidden = index !== 13;
    informationShareControls.hidden = index !== 6;
    if (index === 6) populateInformationShareOptions();
    if (!entry) {
      playerDataDescription.textContent = "이 패널의 읽기 데이터 연결은 아직 구현되지 않았습니다.";
      playerDataContent.textContent = "현재 서버가 제공하는 안전한 플레이어 읽기 모델에 해당 항목이 없습니다.";
    } else {
      const [path, description] = entry;
      const value = path.split(".").reduce((current, key) => current && current[key], playerReadModel);
      playerDataDescription.textContent = description;
      playerDataContent.textContent = JSON.stringify(value ?? null, null, 2);
    }
    playerDataPanel.hidden = false;
  }

  const nav = document.getElementById("panel-navigation");
  const title = document.getElementById("panel-title");
  const description = document.getElementById("panel-description");
  const number = document.getElementById("panel-number");
  const breadcrumb = document.getElementById("breadcrumb-current");
  const connection = document.querySelector(".connection-state");
  const accountStatus = document.getElementById("account-status");
  const loginButton = document.getElementById("kakao-login");
  const logoutButton = document.getElementById("kakao-logout");
  const backgroundSelect = document.getElementById("starting-background");
  const backgroundDetails = document.getElementById("starting-background-details");
  const campaignCreateCard = document.getElementById("campaign-create-card");
  const campaignCreateForm = document.getElementById("campaign-create-form");
  const campaignCreateResult = document.getElementById("campaign-create-result");
  const campaignCreateSubmit = document.getElementById("campaign-create-submit");
  let startingBackgrounds = [];
  function renderStartingBackground() {
    const selected = startingBackgrounds.find(item => item.background_id === backgroundSelect.value);
    if (!selected) return;
    backgroundDetails.textContent = [
      selected.label,
      `소속: ${selected.faction || "무소속"}`,
      `출신 권역: ${selected.region}`,
      `시작 위치: ${selected.location}`,
      `기본 무기: ${selected.weapon_name} (${selected.weapon_type}, ${selected.weapon_weight_kg}kg)`,
      `의복: ${selected.clothing_name} (${selected.clothing_weight_kg}kg)`,
      `기초 무학: ${selected.training_name}`,
      `시작 화폐: ${selected.currency_wen.toLocaleString("ko-KR")}문`,
      "공통 시작 경지: 삼류 초입 · 기본 경맥/단전 용량: 각 10 · 시작 MP: 90",
      "초식 피해·AP/MP 비용·체질/음양 효과는 임의로 부여하지 않음"
    ].join("\n");
  }
  async function loadStartingBackgrounds() {
    try {
      const response = await fetch("/api/v1/campaign/blueprint", { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("시작 배경을 불러오지 못했습니다.");
      const blueprint = await response.json();
      startingBackgrounds = blueprint.starting_backgrounds || [];
      backgroundSelect.replaceChildren();
      for (const item of startingBackgrounds) {
        const option = document.createElement("option");
        option.value = item.background_id;
        option.textContent = item.label;
        backgroundSelect.append(option);
      }
      renderStartingBackground();
    } catch (_error) {
      backgroundSelect.replaceChildren();
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "시작 배경을 불러오지 못했습니다.";
      backgroundSelect.append(option);
      backgroundDetails.textContent = "API 연결을 확인해 주세요.";
    }
  }
  backgroundSelect.addEventListener("change", renderStartingBackground);
  loadStartingBackgrounds();
  loginButton.addEventListener("click", () => {
    window.location.assign("/api/v1/auth/kakao/login");
  });
  logoutButton.addEventListener("click", async () => {
    logoutButton.disabled = true;
    try {
      const response = await fetch("/api/v1/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("로그아웃 요청 실패");
      window.location.reload();
    } catch (error) {
      accountStatus.textContent = error.message;
      logoutButton.disabled = false;
    }
  });

  async function connectAccount() {
    try {
      const response = await fetch("/api/v1/auth/me", {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      if (response.status === 401) {
        accountStatus.textContent = "로그인되지 않음";
        loginButton.hidden = false;
        logoutButton.hidden = true;
        campaignCreateCard.hidden = true;
        return;
      }
      if (!response.ok) throw new Error("계정 확인 실패");
      const account = await response.json();
      accountStatus.textContent = "카카오 계정 연결됨 · 캐릭터 생성 대기";
      loginButton.hidden = true;
      logoutButton.hidden = false;
      const playerResponse = await fetch("/api/v1/player/view", {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      if (playerResponse.ok) {
        playerReadModel = await playerResponse.json();
        document.querySelector(".data-pending").hidden = true;
        accountStatus.textContent = "카카오 계정 · 플레이어 데이터 연결됨";
        campaignCreateCard.hidden = true;
        renderPlayerPanel(0);
      } else if (playerResponse.status === 409) {
        campaignCreateCard.hidden = false;
        accountStatus.textContent = "카카오 계정 연결됨 · 첫 캐릭터 생성 가능";
      } else {
        accountStatus.textContent = "카카오 계정 연결됨 · 플레이어 조회 대기";
      }
    } catch (_error) {
      accountStatus.textContent = "계정 연결 상태 확인 실패";
    }
  }

  campaignCreateForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!campaignCreateForm.reportValidity()) return;
    if (!backgroundSelect.value) {
      campaignCreateResult.textContent = "시작 배경을 먼저 선택해 주세요.";
      return;
    }
    const values = new FormData(campaignCreateForm);
    const payload = {
      background_id: backgroundSelect.value,
      name: String(values.get("name")).trim(),
      age: Number(values.get("age")),
      gender: String(values.get("gender")).trim()
    };
    campaignCreateSubmit.disabled = true;
    campaignCreateResult.textContent = "서버에서 캐릭터를 생성하고 있습니다...";
    try {
      const response = await fetch("/api/v1/campaign/initialize", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      campaignCreateCard.hidden = true;
      document.querySelector(".data-pending").hidden = true;
      const worldSeedSummary = result.world_seed
        ? `초기 NPC ${result.world_seed.npc_count}명·세력 ${result.world_seed.faction_count}개 배치`
        : "초기 세계 데이터 상태 확인 필요";
      accountStatus.textContent = `캐릭터 생성 완료 · ${worldSeedSummary} · 계정별 SQLite 자동 저장 · 재시작 복원은 검증 대기`;
      renderPlayerPanel(0);
    } catch (error) {
      campaignCreateResult.textContent = `캐릭터 생성 실패: ${error.message}`;
    } finally {
      campaignCreateSubmit.disabled = false;
    }
  });

  informationShareForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!informationShareForm.reportValidity() || !playerReadModel) return;
    const recipientId = document.getElementById("information-share-recipient").value.trim();
    const sourceInformationId = document.getElementById("information-share-source").value;
    if (!sourceInformationId) {
      informationShareResult.textContent = "전달할 확인 정보가 없습니다.";
      return;
    }
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    informationShareResult.textContent = "정보 전달 중...";
    const submit = informationShareForm.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const response = await fetch("/api/v1/player/actions/share-information", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({
          recipient_id: recipientId,
          source_information_id: sourceInformationId,
          expected_world_tick: expectedWorldTick
        })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      renderPlayerPanel(currentPanelIndex);
      informationShareResult.textContent = `정보 전달 완료 · 전달 방식: 정확 전달 · 상대의 믿음 여부는 미판정`;
      informationShareForm.reset();
    } catch (error) {
      informationShareResult.textContent = `정보 전달 실패: ${error.message}`;
    } finally {
      submit.disabled = false;
    }
  });

  questAcceptForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!questAcceptForm.reportValidity() || !playerReadModel) return;
    const questId = document.getElementById("quest-accept-id").value.trim();
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    questAcceptResult.textContent = "퀘스트 수락 처리 중...";
    const submit = questAcceptForm.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const response = await fetch("/api/v1/player/actions/accept-quest", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ quest_id: questId, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      renderPlayerPanel(currentPanelIndex);
      questAcceptResult.textContent = `퀘스트 ${questId} 수락 완료 · 계정 SQLite 자동 저장`;
      questAcceptForm.reset();
    } catch (error) {
      questAcceptResult.textContent = `퀘스트 수락 실패: ${error.message}`;
    } finally {
      submit.disabled = false;
    }
  });

  questAbandonForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!questAbandonForm.reportValidity() || !playerReadModel) return;
    const questId = document.getElementById("quest-abandon-id").value.trim();
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    questAbandonResult.textContent = "퀘스트 포기 처리 중...";
    const submit = questAbandonForm.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const response = await fetch("/api/v1/player/actions/abandon-quest", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ quest_id: questId, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      renderPlayerPanel(currentPanelIndex);
      questAbandonResult.textContent = `퀘스트 ${questId} 포기 완료 · 선점 상태는 정본 규칙에 따라 해제`;
      questAbandonForm.reset();
    } catch (error) {
      questAbandonResult.textContent = `퀘스트 포기 실패: ${error.message}`;
    } finally {
      submit.disabled = false;
    }
  });

  refreshPlayerViewButton.addEventListener("click", async () => {
    refreshPlayerViewButton.disabled = true;
    worldTimeActionResult.textContent = "계정의 최신 플레이 상태를 조회하고 있습니다...";
    try {
      const response = await fetch("/api/v1/player/view", {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result;
      worldTimeActionResult.textContent =
        `플레이 상태를 새로 불러왔습니다. 현재: ${playerReadModel.dashboard.world_clock.datetime}`;
      renderPlayerPanel(currentPanelIndex);
    } catch (error) {
      worldTimeActionResult.textContent = `새로고침 실패: ${error.message}`;
    } finally {
      refreshPlayerViewButton.disabled = false;
    }
  });

  advanceWorldTimeButton.addEventListener("click", async () => {
    if (!playerReadModel) return;
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    advanceWorldTimeButton.disabled = true;
    worldTimeActionResult.textContent = "정본 세계 시계와 NPC 일정을 처리하고 있습니다...";
    try {
      const response = await fetch("/api/v1/player/actions/advance-time", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ elapsed_shijin: 1, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      worldTimeActionResult.textContent =
        `세계 시계가 ${result.elapsed_shijin}시진 진행되었습니다. 현재: ${playerReadModel.dashboard.world_clock.datetime}`;
      renderPlayerPanel(currentPanelIndex);
    } catch (error) {
      worldTimeActionResult.textContent = `시간 진행 실패: ${error.message}`;
    } finally {
      advanceWorldTimeButton.disabled = false;
    }
  });

  const pendingTitle = document.querySelector(".data-pending h3");
  const pendingText = document.querySelector(".data-pending p");
  const pendingFootnote = document.querySelector(".pending-footnote");

  panels.forEach(([name, detail], index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "panel-link";
    button.textContent = name;
    button.setAttribute("aria-pressed", index === 0 ? "true" : "false");
    button.addEventListener("click", () => {
      const marketTool = document.getElementById("market-quote-tool");
      marketTool.hidden = index !== 18;
      currentPanelIndex = index;
      nav.querySelectorAll(".panel-link").forEach((item) => {
        item.setAttribute("aria-pressed", item === button ? "true" : "false");
      });
      title.textContent = name;
      description.textContent = detail;
      breadcrumb.textContent = name;
      number.textContent = `PANEL ${String(index + 1).padStart(2, "0")} / ${panels.length}`;
      if (playerReadModel) renderPlayerPanel(index);
    });
    nav.appendChild(button);
  });
  description.textContent = panels[0][1];

  async function connectApi() {
    try {
      const [blueprintResponse, readinessResponse] = await Promise.all([
        fetch("/api/v1/campaign/blueprint", { headers: { Accept: "application/json" } }),
        fetch("/api/v1/runtime/readiness", { headers: { Accept: "application/json" } })
      ]);
      if (!blueprintResponse.ok || !readinessResponse.ok) {
        throw new Error("API response was not successful");
      }
      const blueprint = await blueprintResponse.json();
      const readiness = await readinessResponse.json();
      connection.textContent = readiness.playable_beta
        ? "게임 세션 연결"
        : "API 연결됨 · 캠페인 시작 전";
      pendingTitle.textContent = "신규 캠페인 시작 준비";
      pendingText.textContent =
        `정본 시작 시점은 ${blueprint.start.gregorian.replace("T", " ")} (${blueprint.start.shijin}), ${blueprint.start.dynasty} ${blueprint.start.emperor} · ${blueprint.start.reign}입니다. 플레이어 캐릭터와 초기 세계 상태는 아직 생성되지 않았습니다.`;
      const blockerMessages = readiness.blocker_messages || {};
      pendingFootnote.textContent =
        `실제 플레이 전 남은 연동: ${readiness.blockers.map((code) => blockerMessages[code] || code).join(" / ")} 이 화면은 임의의 캐릭터·NPC·수치 데이터를 만들지 않습니다.`;
    } catch (_error) {
      connection.textContent = "게임 API 연결 실패";
      pendingTitle.textContent = "게임 데이터 연결 대기";
      pendingText.textContent = "캠페인 API에 연결하지 못했습니다. 캐릭터와 세계 데이터는 표시하지 않습니다.";
    }
  }

  const marketForm = document.getElementById("market-quote-form");
  const marketResult = document.getElementById("market-quote-result");

  marketForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!marketForm.reportValidity()) return;
    const values = new FormData(marketForm);
    const payload = {
      base_price_wen: Number(values.get("base_price_wen")),
      supply_index: Number(values.get("supply_index")),
      demand_index: Number(values.get("demand_index")),
      regional_price_index_percent: Number(values.get("regional_price_index_percent"))
    };
    marketResult.textContent = "참고 시세 계산 중...";
    try {
      const response = await fetch("/api/v1/economy/market-quote", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      marketResult.textContent = JSON.stringify(result, null, 2);
    } catch (error) {
      marketResult.textContent = `시세 계산 실패: ${error.message}`;
    }
  });

  const barterForm = document.getElementById("barter-compare-form");
  const barterResult = document.getElementById("barter-compare-result");

  barterForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!barterForm.reportValidity()) return;
    const values = new FormData(barterForm);
    const parseValues = (raw) => {
      const parts = String(raw).split(",").map((part) => part.trim());
      if (parts.some((part) => !/^[1-9][0-9]*$/.test(part))) return null;
      return parts.map(Number);
    };
    const offered = parseValues(values.get("offered_values"));
    const requested = parseValues(values.get("requested_values"));
    if (!offered || !requested) {
      barterResult.textContent = "각 물품 가치는 1 이상의 정수로 입력하고 쉼표로 구분해 주세요.";
      return;
    }
    barterResult.textContent = "물물교환 가치 비교 중...";
    try {
      const response = await fetch("/api/v1/economy/barter-compare", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ offered_values_wen: offered, requested_values_wen: requested })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      barterResult.textContent = JSON.stringify(result, null, 2);
    } catch (error) {
      barterResult.textContent = `비교 실패: ${error.message}`;
    }
  });

  const previewForm = document.getElementById("character-roll-preview-form");
  const previewResult = document.getElementById("character-roll-preview-result");
  const renderCharacterPreview = (result) => {
    const statLabels = {
      STR: "근력", AGI: "민첩", STA: "체력", DUR: "내구", SENSE: "감각"
    };
    const lines = [
      "캐릭터 생성 미리보기 · 저장되지 않음",
      `재능: ${result.talent.grade} (D100 ${result.talent.roll})`,
      `심법 동시 보유 한도: ${result.talent.simultaneous_meditation_method_limit}개`,
      "",
      "핵심 능력치"
    ];
    Object.entries(result.core_stats).forEach(([key, value]) => {
      lines.push(`- ${statLabels[key] || key}: ${value.value} (D100 ${value.roll})`);
    });
    if (result.weapon_affinity) {
      const modifier = result.weapon_affinity.modifier;
      lines.push(
        "",
        `무기 적성: ${result.weapon_affinity.weapon_type} · ${result.weapon_affinity.grade} (D100 ${result.weapon_affinity.roll})`,
        `적중 보정: ${modifier.hit_bonus_percentage_points >= 0 ? "+" : ""}${modifier.hit_bonus_percentage_points}%p`,
        `피해 보정: ${modifier.damage_bonus_percent}%`
      );
    }
    if (result.constitution_rarity) {
      lines.push(
        "",
        `체질 희귀도: ${result.constitution_rarity.rarity} (D1000 ${result.constitution_rarity.roll})`,
        "세부 체질 유형과 실제 효과는 미확정"
      );
    }
    if (result.yin_yang_tendency) {
      lines.push(
        `음양 성향: ${result.yin_yang_tendency.type} · ${result.yin_yang_tendency.rarity} (D100 ${result.yin_yang_tendency.roll})`,
        "유형별 수치 효과는 미확정"
      );
    }
    if (result.hp_preview) {
      lines.push(
        "",
        "HP 계산 참고 (최종 HP 아님)",
        `STA 반영분: +${result.hp_preview.sta_component}`,
        `미확정 보정 전 기준값: ${result.hp_preview.base_before_unresolved_bonuses}`,
        `미확정 보정: ${result.hp_preview.unresolved_components.join(", ")}`
      );
    }
    if (result.unclassified_rolls && Object.keys(result.unclassified_rolls).length) {
      lines.push("", "분류 규칙 미확정 원시 판정");
      Object.entries(result.unclassified_rolls).forEach(([key, value]) => {
        lines.push(`- ${key}: ${value.die} ${value.roll} (유형·효과 미판정)`);
      });
    }
    const statusLabels = {
      resolved: "확정",
      raw_roll_only: "원시 주사위만 확보",
      rarity_classified_subtype_unresolved: "희귀도 판정 완료·세부 유형 미확정",
      resolved_type_effect_unresolved: "유형 판정 완료·수치 효과 미확정",
      partial: "일부 계산",
      unresolved: "미확정"
    };
    lines.push("", "캐릭터 생성 항목별 판정 상태");
    Object.entries(result.creation_field_status || {}).forEach(([field, entry]) => {
      lines.push(`- ${field}: ${statusLabels[entry.status] || entry.status} · ${entry.detail}`);
    });
    lines.push("", "아직 확정되지 않은 생성 항목");
    result.unresolved_creation_fields.forEach((field) => lines.push(`- ${field}`));
    if (result.roll_source === "server_secure_random") {
      lines.push("", "주사위 출처: 서버 보안 난수");
    }
    lines.push("", "이 결과는 판정 참고용이며 캐릭터나 캠페인에 반영되지 않았습니다.");
    return lines.join("\n");
  };

  const randomRollButton = document.getElementById("random-character-roll");
  randomRollButton.addEventListener("click", async () => {
    const weaponType = String(new FormData(previewForm).get("weapon_type") || "").trim();
    if (!weaponType) {
      previewForm.elements.namedItem("weapon_type").setCustomValidity("무기 종류를 먼저 입력해 주세요.");
      previewForm.elements.namedItem("weapon_type").reportValidity();
      previewForm.elements.namedItem("weapon_type").setCustomValidity("");
      return;
    }
    randomRollButton.disabled = true;
    previewResult.textContent = "서버에서 D100/D1000 판정을 진행하는 중...";
    try {
      const response = await fetch("/api/v1/character/roll-preview/random", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ weapon_type: weaponType })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      const rolls = {
        talent_roll: result.talent.roll,
        STR: result.core_stats.STR.roll,
        AGI: result.core_stats.AGI.roll,
        STA: result.core_stats.STA.roll,
        DUR: result.core_stats.DUR.roll,
        SENSE: result.core_stats.SENSE.roll,
        weapon_affinity_roll: result.weapon_affinity.roll,
        constitution_roll: result.constitution_rarity.roll,
        yin_yang_roll: result.yin_yang_tendency.roll
      };
      Object.entries(rolls).forEach(([name, value]) => {
        previewForm.elements.namedItem(name).value = value;
      });
      previewResult.textContent = renderCharacterPreview(result);
    } catch (error) {
      previewResult.textContent = `주사위 판정 실패: ${error.message}`;
    } finally {
      randomRollButton.disabled = false;
    }
  });

  previewForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!previewForm.reportValidity()) return;
    const values = new FormData(previewForm);
    const payload = {
      talent_roll: Number(values.get("talent_roll")),
      core_stat_rolls: {
        STR: Number(values.get("STR")),
        AGI: Number(values.get("AGI")),
        STA: Number(values.get("STA")),
        DUR: Number(values.get("DUR")),
        SENSE: Number(values.get("SENSE"))
      },
      weapon_type: String(values.get("weapon_type")).trim(),
      weapon_affinity_roll: Number(values.get("weapon_affinity_roll")),
      constitution_roll: Number(values.get("constitution_roll")),
      yin_yang_roll: Number(values.get("yin_yang_roll"))
    };
    previewResult.textContent = "판정 중...";
    try {
      const response = await fetch("/api/v1/character/roll-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      previewResult.textContent = renderCharacterPreview(result);
    } catch (error) {
      previewResult.textContent = `판정 실패: ${error.message}`;
    }
  });

  connectApi();
  connectAccount();
})();
    event.preventDefault();
    if (!questAcceptForm.reportValidity() || !playerReadModel) return;
    const questId = document.getElementById("quest-accept-id").value.trim();
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    questAcceptResult.textContent = "퀘스트 수락 처리 중...";
    const submit = questAcceptForm.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const response = await fetch("/api/v1/player/actions/accept-quest", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ quest_id: questId, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      renderPlayerPanel(currentPanelIndex);
      questAcceptResult.textContent = `퀘스트 ${questId} 수락 완료 · 계정 SQLite 자동 저장`;
      questAcceptForm.reset();
    } catch (error) {
      questAcceptResult.textContent = `퀘스트 수락 실패: ${error.message}`;
    } finally {
      submit.disabled = false;
    }
  });

  questAbandonForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!questAbandonForm.reportValidity() || !playerReadModel) return;
    const questId = document.getElementById("quest-abandon-id").value.trim();
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    questAbandonResult.textContent = "퀘스트 포기 처리 중...";
    const submit = questAbandonForm.querySelector("button[type='submit']");
    submit.disabled = true;
    try {
      const response = await fetch("/api/v1/player/actions/abandon-quest", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ quest_id: questId, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      renderPlayerPanel(currentPanelIndex);
      questAbandonResult.textContent = `퀘스트 ${questId} 포기 완료 · 선점 상태는 정본 규칙에 따라 해제`;
      questAbandonForm.reset();
    } catch (error) {
      questAbandonResult.textContent = `퀘스트 포기 실패: ${error.message}`;
    } finally {
      submit.disabled = false;
    }
  });

  refreshPlayerViewButton.addEventListener("click", async () => {
    refreshPlayerViewButton.disabled = true;
    worldTimeActionResult.textContent = "계정의 최신 플레이 상태를 조회하고 있습니다...";
    try {
      const response = await fetch("/api/v1/player/view", {
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result;
      worldTimeActionResult.textContent =
        `플레이 상태를 새로 불러왔습니다. 현재: ${playerReadModel.dashboard.world_clock.datetime}`;
      renderPlayerPanel(currentPanelIndex);
    } catch (error) {
      worldTimeActionResult.textContent = `새로고침 실패: ${error.message}`;
    } finally {
      refreshPlayerViewButton.disabled = false;
    }
  });

  advanceWorldTimeButton.addEventListener("click", async () => {
    if (!playerReadModel) return;
    const expectedWorldTick = playerReadModel.dashboard.world_clock.tick;
    advanceWorldTimeButton.disabled = true;
    worldTimeActionResult.textContent = "정본 세계 시계와 NPC 일정을 처리하고 있습니다...";
    try {
      const response = await fetch("/api/v1/player/actions/advance-time", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ elapsed_shijin: 1, expected_world_tick: expectedWorldTick })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      playerReadModel = result.player;
      worldTimeActionResult.textContent =
        `세계 시계가 ${result.elapsed_shijin}시진 진행되었습니다. 현재: ${playerReadModel.dashboard.world_clock.datetime}`;
      renderPlayerPanel(currentPanelIndex);
    } catch (error) {
      worldTimeActionResult.textContent = `시간 진행 실패: ${error.message}`;
    } finally {
      advanceWorldTimeButton.disabled = false;
    }
  });

  const pendingTitle = document.querySelector(".data-pending h3");
  const pendingText = document.querySelector(".data-pending p");
  const pendingFootnote = document.querySelector(".pending-footnote");

  panels.forEach(([name, detail], index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "panel-link";
    button.textContent = name;
    button.setAttribute("aria-pressed", index === 0 ? "true" : "false");
    button.addEventListener("click", () => {
      const marketTool = document.getElementById("market-quote-tool");
      marketTool.hidden = index !== 18;
      currentPanelIndex = index;
      nav.querySelectorAll(".panel-link").forEach((item) => {
        item.setAttribute("aria-pressed", item === button ? "true" : "false");
      });
      title.textContent = name;
      description.textContent = detail;
      breadcrumb.textContent = name;
      number.textContent = `PANEL ${String(index + 1).padStart(2, "0")} / ${panels.length}`;
      if (playerReadModel) renderPlayerPanel(index);
    });
    nav.appendChild(button);
  });
  description.textContent = panels[0][1];

  async function connectApi() {
    try {
      const [blueprintResponse, readinessResponse] = await Promise.all([
        fetch("/api/v1/campaign/blueprint", { headers: { Accept: "application/json" } }),
        fetch("/api/v1/runtime/readiness", { headers: { Accept: "application/json" } })
      ]);
      if (!blueprintResponse.ok || !readinessResponse.ok) {
        throw new Error("API response was not successful");
      }
      const blueprint = await blueprintResponse.json();
      const readiness = await readinessResponse.json();
      connection.textContent = readiness.playable_beta
        ? "게임 세션 연결"
        : "API 연결됨 · 캠페인 시작 전";
      pendingTitle.textContent = "신규 캠페인 시작 준비";
      pendingText.textContent =
        `정본 시작 시점은 ${blueprint.start.gregorian.replace("T", " ")} (${blueprint.start.shijin}), ${blueprint.start.dynasty} ${blueprint.start.emperor} · ${blueprint.start.reign}입니다. 플레이어 캐릭터와 초기 세계 상태는 아직 생성되지 않았습니다.`;
      const blockerMessages = readiness.blocker_messages || {};
      pendingFootnote.textContent =
        `실제 플레이 전 남은 연동: ${readiness.blockers.map((code) => blockerMessages[code] || code).join(" / ")} 이 화면은 임의의 캐릭터·NPC·수치 데이터를 만들지 않습니다.`;
    } catch (_error) {
      connection.textContent = "게임 API 연결 실패";
      pendingTitle.textContent = "게임 데이터 연결 대기";
      pendingText.textContent = "캠페인 API에 연결하지 못했습니다. 캐릭터와 세계 데이터는 표시하지 않습니다.";
    }
  }

  const marketForm = document.getElementById("market-quote-form");
  const marketResult = document.getElementById("market-quote-result");

  marketForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!marketForm.reportValidity()) return;
    const values = new FormData(marketForm);
    const payload = {
      base_price_wen: Number(values.get("base_price_wen")),
      supply_index: Number(values.get("supply_index")),
      demand_index: Number(values.get("demand_index")),
      regional_price_index_percent: Number(values.get("regional_price_index_percent"))
    };
    marketResult.textContent = "참고 시세 계산 중...";
    try {
      const response = await fetch("/api/v1/economy/market-quote", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      marketResult.textContent = JSON.stringify(result, null, 2);
    } catch (error) {
      marketResult.textContent = `시세 계산 실패: ${error.message}`;
    }
  });

  const barterForm = document.getElementById("barter-compare-form");
  const barterResult = document.getElementById("barter-compare-result");

  barterForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!barterForm.reportValidity()) return;
    const values = new FormData(barterForm);
    const parseValues = (raw) => {
      const parts = String(raw).split(",").map((part) => part.trim());
      if (parts.some((part) => !/^[1-9][0-9]*$/.test(part))) return null;
      return parts.map(Number);
    };
    const offered = parseValues(values.get("offered_values"));
    const requested = parseValues(values.get("requested_values"));
    if (!offered || !requested) {
      barterResult.textContent = "각 물품 가치는 1 이상의 정수로 입력하고 쉼표로 구분해 주세요.";
      return;
    }
    barterResult.textContent = "물물교환 가치 비교 중...";
    try {
      const response = await fetch("/api/v1/economy/barter-compare", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ offered_values_wen: offered, requested_values_wen: requested })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      barterResult.textContent = JSON.stringify(result, null, 2);
    } catch (error) {
      barterResult.textContent = `비교 실패: ${error.message}`;
    }
  });

  const previewForm = document.getElementById("character-roll-preview-form");
  const previewResult = document.getElementById("character-roll-preview-result");
  const renderCharacterPreview = (result) => {
    const statLabels = {
      STR: "근력", AGI: "민첩", STA: "체력", DUR: "내구", SENSE: "감각"
    };
    const lines = [
      "캐릭터 생성 미리보기 · 저장되지 않음",
      `재능: ${result.talent.grade} (D100 ${result.talent.roll})`,
      `심법 동시 보유 한도: ${result.talent.simultaneous_meditation_method_limit}개`,
      "",
      "핵심 능력치"
    ];
    Object.entries(result.core_stats).forEach(([key, value]) => {
      lines.push(`- ${statLabels[key] || key}: ${value.value} (D100 ${value.roll})`);
    });
    if (result.weapon_affinity) {
      const modifier = result.weapon_affinity.modifier;
      lines.push(
        "",
        `무기 적성: ${result.weapon_affinity.weapon_type} · ${result.weapon_affinity.grade} (D100 ${result.weapon_affinity.roll})`,
        `적중 보정: ${modifier.hit_bonus_percentage_points >= 0 ? "+" : ""}${modifier.hit_bonus_percentage_points}%p`,
        `피해 보정: ${modifier.damage_bonus_percent}%`
      );
    }
    if (result.constitution_rarity) {
      lines.push(
        "",
        `체질 희귀도: ${result.constitution_rarity.rarity} (D1000 ${result.constitution_rarity.roll})`,
        "세부 체질 유형과 실제 효과는 미확정"
      );
    }
    if (result.yin_yang_tendency) {
      lines.push(
        `음양 성향: ${result.yin_yang_tendency.type} · ${result.yin_yang_tendency.rarity} (D100 ${result.yin_yang_tendency.roll})`,
        "유형별 수치 효과는 미확정"
      );
    }
    if (result.hp_preview) {
      lines.push(
        "",
        "HP 계산 참고 (최종 HP 아님)",
        `STA 반영분: +${result.hp_preview.sta_component}`,
        `미확정 보정 전 기준값: ${result.hp_preview.base_before_unresolved_bonuses}`,
        `미확정 보정: ${result.hp_preview.unresolved_components.join(", ")}`
      );
    }
    if (result.unclassified_rolls && Object.keys(result.unclassified_rolls).length) {
      lines.push("", "분류 규칙 미확정 원시 판정");
      Object.entries(result.unclassified_rolls).forEach(([key, value]) => {
        lines.push(`- ${key}: ${value.die} ${value.roll} (유형·효과 미판정)`);
      });
    }
    const statusLabels = {
      resolved: "확정",
      raw_roll_only: "원시 주사위만 확보",
      rarity_classified_subtype_unresolved: "희귀도 판정 완료·세부 유형 미확정",
      resolved_type_effect_unresolved: "유형 판정 완료·수치 효과 미확정",
      partial: "일부 계산",
      unresolved: "미확정"
    };
    lines.push("", "캐릭터 생성 항목별 판정 상태");
    Object.entries(result.creation_field_status || {}).forEach(([field, entry]) => {
      lines.push(`- ${field}: ${statusLabels[entry.status] || entry.status} · ${entry.detail}`);
    });
    lines.push("", "아직 확정되지 않은 생성 항목");
    result.unresolved_creation_fields.forEach((field) => lines.push(`- ${field}`));
    if (result.roll_source === "server_secure_random") {
      lines.push("", "주사위 출처: 서버 보안 난수");
    }
    lines.push("", "이 결과는 판정 참고용이며 캐릭터나 캠페인에 반영되지 않았습니다.");
    return lines.join("\n");
  };

  const randomRollButton = document.getElementById("random-character-roll");
  randomRollButton.addEventListener("click", async () => {
    const weaponType = String(new FormData(previewForm).get("weapon_type") || "").trim();
    if (!weaponType) {
      previewForm.elements.namedItem("weapon_type").setCustomValidity("무기 종류를 먼저 입력해 주세요.");
      previewForm.elements.namedItem("weapon_type").reportValidity();
      previewForm.elements.namedItem("weapon_type").setCustomValidity("");
      return;
    }
    randomRollButton.disabled = true;
    previewResult.textContent = "서버에서 D100/D1000 판정을 진행하는 중...";
    try {
      const response = await fetch("/api/v1/character/roll-preview/random", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ weapon_type: weaponType })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      const rolls = {
        talent_roll: result.talent.roll,
        STR: result.core_stats.STR.roll,
        AGI: result.core_stats.AGI.roll,
        STA: result.core_stats.STA.roll,
        DUR: result.core_stats.DUR.roll,
        SENSE: result.core_stats.SENSE.roll,
        weapon_affinity_roll: result.weapon_affinity.roll,
        constitution_roll: result.constitution_rarity.roll,
        yin_yang_roll: result.yin_yang_tendency.roll
      };
      Object.entries(rolls).forEach(([name, value]) => {
        previewForm.elements.namedItem(name).value = value;
      });
      previewResult.textContent = renderCharacterPreview(result);
    } catch (error) {
      previewResult.textContent = `주사위 판정 실패: ${error.message}`;
    } finally {
      randomRollButton.disabled = false;
    }
  });

  previewForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!previewForm.reportValidity()) return;
    const values = new FormData(previewForm);
    const payload = {
      talent_roll: Number(values.get("talent_roll")),
      core_stat_rolls: {
        STR: Number(values.get("STR")),
        AGI: Number(values.get("AGI")),
        STA: Number(values.get("STA")),
        DUR: Number(values.get("DUR")),
        SENSE: Number(values.get("SENSE"))
      },
      weapon_type: String(values.get("weapon_type")).trim(),
      weapon_affinity_roll: Number(values.get("weapon_affinity_roll")),
      constitution_roll: Number(values.get("constitution_roll")),
      yin_yang_roll: Number(values.get("yin_yang_roll"))
    };
    previewResult.textContent = "판정 중...";
    try {
      const response = await fetch("/api/v1/character/roll-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : JSON.stringify(result.detail));
      }
      previewResult.textContent = renderCharacterPreview(result);
    } catch (error) {
      previewResult.textContent = `판정 실패: ${error.message}`;
    }
  });

  connectApi();
  connectAccount();
})();
