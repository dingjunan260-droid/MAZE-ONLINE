/**
 * 迷宫游戏大厅 - 前端主逻辑
 * 数据结构综合实训项目
 */

const SERVER_URL = window.location.origin;
let socket = null;

let currentUser = null;
let currentRoom = null;
let latestRooms = [];
let isHost = false;

let gameState = {
    isPlaying: false,
    isPaused: false,
    maze: null,
    players: {},
    playerPos: null,
    steps: 0,
    startTime: null,
    pauseStartedAt: null,
    elapsedTime: 0,
    mode: "普通模式",
    timeLimit: null,
    gameEndRewardKey: null,
    obstacles: [],
    timerWalls: [],
    timerWallsVisible: true,
    currentTheme: 0,
    config: null,
    viewRange: 3,
    items: [],
    compassActive: false,
    compassTimer: null,
    shieldActive: false,
    sprintBoost: false,
    sprintInvincible: false,
    sprintCooldown: null,
    sprintBoostTimer: null,
    moveSpeed: 1,
    isSolo: false,
    activePlayers: [],
    resetPending: false,
    lastLocalMoveAt: 0,
    pendingMoveUntil: 0,
    pendingMoveTarget: null,
    pendingBlink: false,
    lastDirection: { dr: 0, dc: 1 },
    equipment: {},
    playerSkins: {},
    playerCharacters: {},
    // 角色选择
    selectedCharacter: "aria",
    // 角色动画精灵
    _charSprites: {},
    _charImgs: {},
    // AI 调试面板数据
    aiDebug: {
        enabled: false,
        aiStatus: "等待中",
        aiGoal: "未知",
        pathLength: 0,
        editVersion: 0,
        replanCount: 0,
        lastPathMs: 0,
    },
};

const THEMES = [
    { name: "经典", wall: "#161b22", path: "#e6edf3", bg: "#0d1117", player: "#238636", end: "#3fb950", fog: "#1f2428" },
    { name: "暗夜", wall: "#2d1b69", path: "#8b94ff", bg: "#0d0820", player: "#7c3aed", end: "#a78bfa", fog: "#1f163d" },
    { name: "森林", wall: "#14532d", path: "#86efac", bg: "#052e16", player: "#16a34a", end: "#22c55e", fog: "#14532d" },
    { name: "海洋", wall: "#1e3a5f", path: "#7dd3fc", bg: "#0c1929", player: "#0284c7", end: "#38bdf8", fog: "#1e3a5f" },
    { name: "沙漠", wall: "#78350f", path: "#fcd34d", bg: "#291506", player: "#d97706", end: "#f59e0b", fog: "#451a03" }
];

// CC0 room textures extracted by tools/build_room_tiles.py. They are layered
// lightly over theme colors so custom palettes and dark-mode readability stay intact.
const ROOM_TILE_URLS = {
    grass: "/static/assets/room/grass_detail.png",
    soil: "/static/assets/room/soil_detail.png",
    stone: "/static/assets/room/stone_detail.png",
};
const ROOM_TILE_TEXTURES = Object.fromEntries(
    Object.entries(ROOM_TILE_URLS).map(([key, url]) => {
        const image = new Image();
        image.decoding = "async";
        image.src = url;
        image.addEventListener("load", () => gameState.isPlaying && render(), { once: true });
        return [key, image];
    })
);

function drawRoomTileTexture(kind, x, y, size, alpha) {
    const image = ROOM_TILE_TEXTURES[kind];
    if (!image?.complete || !image.naturalWidth || size < 5) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.imageSmoothingEnabled = false;
    ctx.globalCompositeOperation = "multiply";
    ctx.drawImage(image, x, y, size, size);
    ctx.restore();
}

// 自定义主题（用户设置）
let customTheme = {
    name: "自定义",
    wall: "#161b22",
    path: "#e6edf3",
    bg: "#0d1117",
    player: "#238636",
    end: "#3fb950",
    fog: "#1f2428"
};

const ACHIEVEMENTS = [
    { id: "first_win", name: "初出茅庐", desc: "成功通关第一局", icon: "🎯" },
    { id: "speed_demon", name: "速通大师", desc: "60秒内通关", icon: "⚡" },
    { id: "dark_walker", name: "黑暗探险家", desc: "在黑暗模式下通关", icon: "🌙" },
    { id: "time_warrior", name: "时间战士", desc: "在限时模式下通关", icon: "⏱️" },
    { id: "extreme", name: "极限挑战者", desc: "同时开启黑暗+限时并通关", icon: "🔥" },
    { id: "big_maze", name: "迷宫征服者", desc: "通关30×30以上迷宫", icon: "🏰" },
    { id: "long_walk", name: "长征路上", desc: "累计步数达到1000", icon: "🥾" },
    { id: "persistent", name: "百折不挠", desc: "累计通关10次", icon: "💪" },
    { id: "algorithm_all", name: "算法全能", desc: "用三种算法各通关一次", icon: "🧠" },
    { id: "perfect_run", name: "一气呵成", desc: "不重置直接通关", icon: "✨" }
];

// ── 角色配置定义 ─────────────────────────────────────────────
// ── 角色配置定义（数据驱动，由 manifest.json 驱动）──────────────────────
// manifest.json 路径：/static/assets/characters/manifest.json
const CHARACTER_DEFS = {
    // Aria — 主角色，MVP ready，完整 8 方向精灵
    aria: {
        id: "aria",
        name: "Aria",
        nameZh: "艾莉亚",
        tagline: "轻盈的探险者",
        desc: "敏捷而灵巧的探险家，拥有稳定步伐的天赋，在迷宫中行动迅速。",
        skill: { name: "稳定步伐", desc: "移动时有概率免疫一次障碍物碰撞", icon: "👣" },
        archetype: "explorer",
        color: "#58a6ff",
        accentColor: "#a5d6ff",
        effectClass: "fx-default",
        mazeSprite: "/static/assets/characters/aria/maze2d/maze_8dir.webp",
        mazeConfig: "/static/assets/characters/aria/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/aria/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "mvp_ready",
    },
    // Orin — 占位角色，美术资源未完成时回退到 Aria 精灵
    orin: {
        id: "orin",
        name: "Orin",
        nameZh: "奥瑞恩",
        tagline: "沉稳的探险者",
        desc: "坚韧而可靠的探险家，体力充沛，适合长距离迷宫挑战。",
        skill: { name: "体力充沛", desc: "每局额外获得一次护盾保护", icon: "🛡️" },
        archetype: "explorer",
        color: "#3fb950",
        accentColor: "#7ee787",
        effectClass: "fx-default",
        mazeSprite: "/static/assets/characters/orin/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/orin/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/orin/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "mvp_ready",
        fallbackTo: null,
    },
    // 别名映射（兼容旧皮肤 ID）
    default_female: null,
    default_male: null,
    // 影刃女 Nyra — 黑银斗篷，带蓝色能量眼
    shadow_female: {
        id: "shadow_female",
        name: "Nyra",
        nameZh: "尼拉",
        tagline: "暗影猎手",
        desc: "神秘的黑银斗篷战士，携带蓝色能量眼，在暗影中如鱼得水。",
        skill: { name: "暗影步", desc: "短距离瞬移，穿透障碍物", icon: "◈" },
        archetype: "shadow",
        color: "#7c3aed",
        accentColor: "#a78bfa",
        effectClass: "fx-shadow",
        mazeSprite: "/static/assets/characters/shadow_female/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/shadow_female/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/shadow_female/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
    // 影刃男 Kael — 黑银斗篷，带蓝色能量眼
    shadow_male: {
        id: "shadow_male",
        name: "Kael",
        nameZh: "凯尔",
        tagline: "暗影猎手",
        desc: "神秘的黑银斗篷战士，携带蓝色能量眼，行动诡谲难测。",
        skill: { name: "暗影步", desc: "短距离瞬移，穿透障碍物", icon: "◈" },
        archetype: "shadow",
        color: "#7c3aed",
        accentColor: "#a78bfa",
        effectClass: "fx-shadow",
        mazeSprite: "/static/assets/characters/shadow_male/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/shadow_male/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/shadow_male/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
    // 星核女 Selene — 星光护甲，带金色核心
    starlight_female: {
        id: "starlight_female",
        name: "Selene",
        nameZh: "塞琳",
        tagline: "星核旅者",
        desc: "星光护甲战士，携带金色能量核心，照亮前路。",
        skill: { name: "星光指引", desc: "自动显示终点方向3秒", icon: "✦" },
        archetype: "starlight",
        color: "#f59e0b",
        accentColor: "#fcd34d",
        effectClass: "fx-starlight",
        mazeSprite: "/static/assets/characters/starlight_female/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/starlight_female/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/starlight_female/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
    // 星核男 Cyrus — 星光护甲，带金色核心
    starlight_male: {
        id: "starlight_male",
        name: "Cyrus",
        nameZh: "塞勒斯",
        tagline: "星核旅者",
        desc: "星光护甲战士，携带金色能量核心，闪耀如星。",
        skill: { name: "星光指引", desc: "自动显示终点方向3秒", icon: "✦" },
        archetype: "starlight",
        color: "#f59e0b",
        accentColor: "#fcd34d",
        effectClass: "fx-starlight",
        mazeSprite: "/static/assets/characters/starlight_male/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/starlight_male/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/starlight_male/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
    // 青焰女 Aeris — 青绿色披风，行动感更强
    flame_female: {
        id: "flame_female",
        name: "Aeris",
        nameZh: "艾丽丝",
        tagline: "青焰游侠",
        desc: "青绿色披风的敏捷战士，动作迅捷如风。",
        skill: { name: "疾风步", desc: "移动速度提升15%", icon: "◆" },
        archetype: "flame",
        color: "#10b981",
        accentColor: "#34d399",
        effectClass: "fx-flame",
        mazeSprite: "/static/assets/characters/flame_female/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/flame_female/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/flame_female/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
    // 青焰男 Riven — 青绿色披风，行动感更强
    flame_male: {
        id: "flame_male",
        name: "Riven",
        nameZh: "里文",
        tagline: "青焰游侠",
        desc: "青绿色披风的敏捷战士，动作迅捷如风。",
        skill: { name: "疾风步", desc: "移动速度提升15%", icon: "◆" },
        archetype: "flame",
        color: "#10b981",
        accentColor: "#34d399",
        effectClass: "fx-flame",
        mazeSprite: "/static/assets/characters/flame_male/maze2d/maze_8dir.png",
        mazeConfig: "/static/assets/characters/flame_male/maze2d/maze_8dir.json",
        portraitNeutral: "/static/assets/characters/flame_male/avatar.webp",
        portraitHappy: null,
        portraitFocused: null,
        scale: 1.0,
        status: "placeholder",
    },
};

// 运行时加载的角色精灵状态
const _spriteState = {
    configs: {},    // charId -> parsed JSON config
    images: {},    // charId -> HTMLImageElement
    loading: {},   // charId -> bool
    frameCache: {}, // `${charId}:${frameIndex}` -> sanitized frame canvas + bbox
};

// 动画帧状态（每角色独立）
const _animState = {
    // charId -> { direction, frame, idle, lastTick, playing }
};

let playerAchievements = loadAchievements();
let playerStats = loadStats();
if (playerStats.revision == null) playerStats.revision = 0;
gameState.selectedCharacter = _resolvePlayableCharacterId(playerStats.activeCharacter || "aria");
let settings = loadSettings();
settings.useCustomTheme = settings.useCustomTheme === true && settings.customTheme ? true : false;

const LOBBY_THEME_IDS = [
    "classic",
    "dawn-garden",
    "sunset-town",
    "forest-ruins",
    "starlight",
    "snow-minimal",
];

let canvas, ctx;
let cellSize = 20;
let gameSidebarCollapsed = localStorage.getItem("mazeGameSidebarCollapsed") === "1";
let lobbySidebarCollapsed = localStorage.getItem("mazeLobbySidebarCollapsed") === "1";
let roomSidebarCollapsed = localStorage.getItem("mazeRoomSidebarCollapsed") === "1";
let roomExpanded = localStorage.getItem("mazeRoomExpanded") === "1";
let gameScaleFactor = Number(localStorage.getItem("mazeGameScaleFactor") || "1");
if (!Number.isFinite(gameScaleFactor)) gameScaleFactor = 1;
gameScaleFactor = Math.max(0.35, Math.min(2.5, gameScaleFactor));
let animationFrame = null;
let toastTimer = null;
let authParticleFrame = null;
let authParticles = [];
let qHeld = false;
let gHeld = false;
let gHoldTimer = null;
let playerEmotes = {};
let waitingMiniCooldownUntil = 0;
let selectedWardrobeSkin = playerStats.activeSkin || "default";
let skinShowcaseRuntime = null;
let skinShowcaseToken = 0;
let characterShowcaseRuntime = null;
let characterShowcaseToken = 0;

const BGM_PRESETS = {
    off: { name: "关闭", tempo: 700, chords: [] },
    calm: {
        name: "星海大厅",
        tempo: 640,
        chords: [[261.63, 329.63, 392.00], [293.66, 369.99, 440.00], [246.94, 329.63, 493.88], [196.00, 293.66, 392.00]],
        melody: [659.25, 587.33, 523.25, 392.00, 493.88, 440.00],
    },
    forest: {
        name: "森林漫步",
        tempo: 560,
        chords: [[220.00, 277.18, 329.63], [196.00, 246.94, 329.63], [246.94, 311.13, 392.00], [174.61, 261.63, 349.23]],
        melody: [440.00, 493.88, 392.00, 329.63, 392.00, 493.88],
    },
    sprint: {
        name: "竞速脉冲",
        tempo: 360,
        chords: [[196.00, 392.00, 493.88], [220.00, 440.00, 554.37], [174.61, 349.23, 523.25], [246.94, 493.88, 587.33]],
        melody: [783.99, 659.25, 587.33, 493.88, 659.25, 783.99],
    },
};

const SHOP_ITEMS = [
    { id: "flashlight", name: "手电筒", icon: "🔦", img: "/static/assets/shop-icons/flashlight.png", price: 80, desc: "黑暗模式视野 +1" },
    { id: "hammer", name: "破墙锤", icon: "🔨", img: "/static/assets/shop-icons/hammer.png", price: 120, desc: "局内按 H，破前方墙或清前方障碍" },
    { id: "power_arm", name: "巨力臂", icon: "🦾", img: "/static/assets/shop-icons/power-arm.png", price: 160, desc: "长按G弹出方向轮盘|WASD选择方向|拾取后再放置|可改变迷宫地形|2次/局" },
    { id: "sprint_shoes", name: "闪烁冲刺靴", icon: "👟", img: "/static/assets/shop-icons/sprint-shoes.png", price: 100, desc: "E键瞬移3格|可穿墙|闪烁时无敌|3秒加速冲刺|5秒冷却|3次/局" },
    { id: "skin_shadow", name: "影刃潜行者", icon: "◈", price: 120, desc: "黑银斗篷，带蓝色能量眼" },
    { id: "skin_starlight", name: "星核旅人", icon: "✦", price: 160, desc: "星光护甲，带金色核心" },
    { id: "skin_ranger", name: "青焰游侠", icon: "◆", price: 180, desc: "青绿色披风，行动感更强" },
];

const EQUIPMENT_ITEMS = SHOP_ITEMS.filter(item => !item.id.startsWith("skin_"));
const SKIN_ITEMS = [
    { id: "default", name: "默认探险者", icon: "●", price: 0, desc: "基础角色，清爽耐看" },
    ...SHOP_ITEMS.filter(item => item.id.startsWith("skin_")),
];

const CHAT_EMOJIS = ["😀","😂","😎","😭","😡","👍","👏","🔥","🎉","💡","❤️","💪","🤝","😱","🤔","✨"];
const GAME_EMOTES = [
    { key: "1", icon: "👍" },
    { key: "2", icon: "😎" },
    { key: "3", icon: "😂" },
    { key: "4", icon: "😱" },
    { key: "5", icon: "❤️" },
    { key: "6", icon: "🔥" },
];

class SoundSystem {
    constructor() {
        this.audioCtx = null;
        this.enabled = settings.soundEnabled !== false;
        this.volume = settings.soundVolume || 0.7;
    }

    init() {
        if (!this.audioCtx) {
            this.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
    }

    playTone(frequency, duration, type = "sine") {
        if (!this.enabled || !this.audioCtx) return;

        const oscillator = this.audioCtx.createOscillator();
        const gainNode = this.audioCtx.createGain();

        oscillator.connect(gainNode);
        gainNode.connect(this.audioCtx.destination);

        oscillator.frequency.value = frequency;
        oscillator.type = type;

        gainNode.gain.setValueAtTime(this.volume * 0.3, this.audioCtx.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.01, this.audioCtx.currentTime + duration);

        oscillator.start();
        oscillator.stop(this.audioCtx.currentTime + duration);
    }

    playMove() { this.playTone(880, 0.1); }
    playHitWall() { this.playTone(140, 0.15); setTimeout(() => this.playTone(110, 0.15), 100); }
    playWin() { this.playTone(523, 0.2); setTimeout(() => this.playTone(659, 0.2), 150); setTimeout(() => this.playTone(784, 0.3), 300); setTimeout(() => this.playTone(1047, 0.4), 450); }
    playLose() { this.playTone(392, 0.3); setTimeout(() => this.playTone(330, 0.3), 200); setTimeout(() => this.playTone(262, 0.4), 400); }
    playAchievement() { this.playTone(440, 0.15); setTimeout(() => this.playTone(554, 0.15), 100); setTimeout(() => this.playTone(659, 0.2), 200); }
    playSprint() { this.playTone(880, 0.1); setTimeout(() => this.playTone(1100, 0.1), 50); setTimeout(() => this.playTone(1320, 0.15), 100); }
    playJoin() { this.playTone(440, 0.1); }
    playLeave() { this.playTone(220, 0.1); }
}

const soundSystem = new SoundSystem();

class MusicSystem {
    constructor() {
        this.audioCtx = null;
        this.timer = null;
        this.index = 0;
        this.enabled = settings.musicEnabled !== false;
        this.preset = settings.bgmPreset || "calm";
        this.volume = settings.musicVolume || 0.18;
    }

    init() {
        if (!this.audioCtx) {
            this.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
    }

    playPreset(presetId = this.preset) {
        this.preset = presetId;
        settings.bgmPreset = presetId;
        saveSettings();
        this.stop();
        if (!this.enabled || presetId === "off") return;
        const preset = BGM_PRESETS[presetId] || BGM_PRESETS.calm;
        if (!preset.chords.length) return;
        this.init();
        this.timer = setInterval(() => {
            this.playChord(preset, this.index);
            this.index++;
        }, preset.tempo);
    }

    playTone(frequency, duration, type = "triangle", gainScale = 1) {
        if (!this.audioCtx) return;
        const osc = this.audioCtx.createOscillator();
        const gain = this.audioCtx.createGain();
        osc.type = type;
        osc.frequency.value = frequency;
        gain.gain.setValueAtTime(this.volume * gainScale, this.audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, this.audioCtx.currentTime + duration);
        osc.connect(gain);
        gain.connect(this.audioCtx.destination);
        osc.start();
        osc.stop(this.audioCtx.currentTime + duration);
    }

    playChord(preset, index) {
        const chord = preset.chords[index % preset.chords.length];
        chord.forEach((freq, i) => {
            setTimeout(() => this.playTone(freq, preset.tempo / 1000 * 0.9, i === 0 ? "sine" : "triangle", i === 0 ? 0.35 : 0.18), i * 28);
        });
        const bass = chord[0] / 2;
        this.playTone(bass, preset.tempo / 1000 * 1.05, "sine", 0.28);
        const melody = preset.melody || [];
        if (melody.length) {
            setTimeout(() => this.playTone(melody[index % melody.length], 0.28, "square", 0.12), preset.tempo * 0.48);
        }
    }

    stop() {
        if (this.timer) clearInterval(this.timer);
        this.timer = null;
    }

    setEnabled(enabled) {
        this.enabled = enabled;
        settings.musicEnabled = enabled;
        saveSettings();
        if (enabled) this.playPreset(this.preset);
        else this.stop();
    }
}

const musicSystem = new MusicSystem();

// ══════════════════════════════════════════════════════════════
//  角色精灵动画系统
// ══════════════════════════════════════════════════════════════

// ── 别名解析 ─────────────────────────────────────────────────────
function _resolveCharId(charId) {
    const def = CHARACTER_DEFS[charId];
    if (!def) {
        // 未知 ID，尝试别名
        if (charId === "default_female") return "aria";
        if (charId === "default_male") return "orin";
        if (charId === "default") return "aria";
        // skin_* 前缀去掉后映射
        if (charId.startsWith("skin_")) {
            const base = charId.replace("skin_", "");
            return _resolveCharId(base);
        }
        return charId;
    }
    if (def === null) {
        // 显式 null = 别名
        if (charId === "default_female") return "aria";
        if (charId === "default_male") return "orin";
        return charId;
    }
    if (def.fallbackTo) return def.fallbackTo;
    return charId;
}

function _resolvePlayableCharacterId(charId) {
    const resolved = _resolveCharId(charId || playerStats.activeCharacter || "aria");
    const def = CHARACTER_DEFS[resolved];
    if (!def || def === null || def.status !== "mvp_ready") return "aria";
    return resolved;
}

async function loadCharacterSprite(charId) {
    // 别名解析
    const resolvedId = _resolveCharId(charId);
    if (_spriteState.configs[resolvedId] && _spriteState.images[resolvedId]) {
        return;
    }
    if (_spriteState.loading[resolvedId]) return;
    _spriteState.loading[resolvedId] = true;

    const def = CHARACTER_DEFS[resolvedId];
    if (!def || def === null) {
        _spriteState.loading[resolvedId] = false;
        return;
    }

    const spritePath = def.mazeSprite;
    const configPath = def.mazeConfig;

    // 加载配置 JSON
    if (configPath) {
        try {
            const resp = await fetch(configPath + "?v=" + Date.now());
            if (resp.ok) {
                const config = await resp.json();
                _spriteState.configs[resolvedId] = config;
            }
        } catch (e) {
            console.warn(`[Sprite] Failed to load config for ${resolvedId}:`, e);
        }
    }

    // 加载图片
    if (!spritePath) {
        // 占位角色，回退到 fallbackTo
        if (def.fallbackTo) {
            _spriteState.loading[resolvedId] = false;
            await loadCharacterSprite(def.fallbackTo);
            return;
        }
        _spriteState.loading[resolvedId] = false;
        return;
    }

    return new Promise((resolve) => {
        const img = new Image();
        img.crossOrigin = "anonymous";
        img.onload = () => {
            _spriteState.images[resolvedId] = img;
            _spriteState.loading[resolvedId] = false;
            resolve();
        };
        img.onerror = () => {
            _spriteState.loading[resolvedId] = false;
            console.warn(`[Sprite] Failed to load sprite image for ${resolvedId}: ${spritePath}`);
            // 回退到 fallbackTo
            if (def.fallbackTo) {
                loadCharacterSprite(def.fallbackTo).then(resolve);
            } else {
                resolve();
            }
        };
        img.src = spritePath + "?v=" + Date.now();
    });
}

function preloadAllCharacterSprites() {
    Object.keys(CHARACTER_DEFS).forEach(charId => {
        if (CHARACTER_DEFS[charId] !== null) {
            loadCharacterSprite(charId);
        }
    });
}

function _getSpriteConfig(charId) {
    return _spriteState.configs[_resolveCharId(charId)] || null;
}

function _getSpriteImage(charId) {
    return _spriteState.images[_resolveCharId(charId)] || null;
}

function _getFrameKey(charId, frameIndex) {
    return `${_resolveCharId(charId)}:${frameIndex}`;
}

function _sanitizeSpriteFrame(charId, img, config, frameIndex) {
    if (!img || !config) return null;
    const key = _getFrameKey(charId, frameIndex);
    if (_spriteState.frameCache[key]) return _spriteState.frameCache[key];

    const frameW = config.frame.width;
    const frameH = config.frame.height;
    const cols = config.sheet.columns;
    const srcX = (frameIndex % cols) * frameW;
    const srcY = Math.floor(frameIndex / cols) * frameH;
    const canvas = document.createElement("canvas");
    canvas.width = frameW;
    canvas.height = frameH;
    const frameCtx = canvas.getContext("2d", { willReadFrequently: true });
    frameCtx.clearRect(0, 0, frameW, frameH);
    frameCtx.drawImage(img, srcX, srcY, frameW, frameH, 0, 0, frameW, frameH);

    const imageData = frameCtx.getImageData(0, 0, frameW, frameH);
    const data = imageData.data;
    const visited = new Uint8Array(frameW * frameH);
    const components = [];
    const alphaAt = (x, y) => data[(y * frameW + x) * 4 + 3];
    for (let y = 0; y < frameH; y++) {
        for (let x = 0; x < frameW; x++) {
            const startIndex = y * frameW + x;
            if (visited[startIndex] || alphaAt(x, y) <= 16) continue;
            const queue = [[x, y]];
            const pixels = [];
            visited[startIndex] = 1;
            let left = x, right = x, top = y, bottom = y;
            for (let qi = 0; qi < queue.length; qi++) {
                const [cx, cy] = queue[qi];
                pixels.push([cx, cy]);
                if (cx < left) left = cx;
                if (cx > right) right = cx;
                if (cy < top) top = cy;
                if (cy > bottom) bottom = cy;
                for (let ny = Math.max(0, cy - 1); ny <= Math.min(frameH - 1, cy + 1); ny++) {
                    for (let nx = Math.max(0, cx - 1); nx <= Math.min(frameW - 1, cx + 1); nx++) {
                        const ni = ny * frameW + nx;
                        if (visited[ni] || alphaAt(nx, ny) <= 16) continue;
                        visited[ni] = 1;
                        queue.push([nx, ny]);
                    }
                }
            }
            components.push({ pixels, area: pixels.length, left, right, top, bottom });
        }
    }

    if (components.length > 1) {
        const main = components.reduce((best, item) => item.area > best.area ? item : best, components[0]);
        components.forEach(component => {
            if (component === main) return;
            const dx = component.right < main.left ? main.left - component.right
                : component.left > main.right ? component.left - main.right : 0;
            const dy = component.bottom < main.top ? main.top - component.bottom
                : component.top > main.bottom ? component.top - main.bottom : 0;
            const farFromBody = Math.max(dx, dy) > 6;
            const tiny = component.area < 700;
            const floatingAbove = component.bottom < main.top + 4;
            const edgeDebris = component.top > frameH - 22 && component.area < 650;
            if ((tiny && farFromBody) || (tiny && floatingAbove) || edgeDebris) {
                component.pixels.forEach(([px, py]) => {
                    data[(py * frameW + px) * 4 + 3] = 0;
                });
            }
        });
        frameCtx.putImageData(imageData, 0, 0);
    }

    const cleanData = frameCtx.getImageData(0, 0, frameW, frameH).data;
    let left = frameW, right = -1, top = frameH, bottom = -1;
    for (let y = 0; y < frameH; y++) {
        for (let x = 0; x < frameW; x++) {
            if (cleanData[(y * frameW + x) * 4 + 3] <= 16) continue;
            if (x < left) left = x;
            if (x > right) right = x;
            if (y < top) top = y;
            if (y > bottom) bottom = y;
        }
    }
    const bbox = right >= left ? { left, top, right, bottom, width: right - left + 1, height: bottom - top + 1 } : null;
    const result = { canvas, bbox, frameW, frameH };
    _spriteState.frameCache[key] = result;
    return result;
}

function _drawNormalizedSpriteFrame(ctx, frame, x, footY, targetHeight, options = {}) {
    if (!frame?.canvas || !frame.bbox) return false;
    const pad = options.pad ?? 2;
    const sx = Math.max(0, frame.bbox.left - pad);
    const sy = Math.max(0, frame.bbox.top - pad);
    const sw = Math.min(frame.frameW - sx, frame.bbox.width + pad * 2);
    const sh = Math.min(frame.frameH - sy, frame.bbox.height + pad * 2);
    const scale = targetHeight / Math.max(1, frame.bbox.height);
    const drawW = sw * scale;
    const drawH = sh * scale;
    const bodyCenterX = (frame.bbox.left + frame.bbox.right + 1) / 2;
    const sourceCenterOffset = (bodyCenterX - sx) * scale;
    const bottomOffset = (frame.bbox.bottom - sy + 1) * scale;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(
        frame.canvas,
        sx, sy, sw, sh,
        x - sourceCenterOffset,
        footY - bottomOffset,
        drawW,
        drawH,
    );
    return true;
}

function _ensureAnimState(actorId, direction) {
    const resolved = _resolveCharId(actorId);
    if (!_animState[resolved]) {
        _animState[resolved] = {
            direction: direction || "S",
            frame: 0,
            idle: true,
            lastTick: Date.now(),
            playing: false,
        };
    }
    if (direction) {
        _animState[resolved].direction = direction;
    }
    return _animState[resolved];
}

// 从 dr/dc 计算最接近的方向 (N/NE/E/SE/S/SW/W/NW)
function _directionFromDelta(dr, dc) {
    const adr = Math.abs(dr), adc = Math.abs(dc);
    if (adr < 0.3 && adc < 0.3) return null; // 不动

    // 8方向阈值
    const diagThresh = 0.4; // |dr-dc| < 此值时视为对角
    const diff = Math.abs(adr - adc);
    if (diff < diagThresh * Math.max(adr, adc, 0.5)) {
        // 对角线
        if (dr < 0 && dc > 0) return "NE";
        if (dr > 0 && dc > 0) return "SE";
        if (dr > 0 && dc < 0) return "SW";
        if (dr < 0 && dc < 0) return "NW";
    }
    // 4方向
    if (adr >= adc) return dr < 0 ? "N" : "S";
    return dc > 0 ? "E" : "W";
}

function _drawCharacterSprite(ctx, img, config, charId, actorId, direction, isMoving, px, py, cs) {
    if (!img || !config) {
        // 回退：绘制程序化角色
        _drawFallbackCharacter(ctx, charId, px, py, cs);
        return;
    }

    const dir = direction || "S";
    const dirData = config.directions[dir];
    if (!dirData) {
        _drawFallbackCharacter(ctx, charId, px, py, cs);
        return;
    }

    const frames = isMoving ? dirData.walk : dirData.idle;
    if (!frames || frames.length === 0) {
        _drawFallbackCharacter(ctx, charId, px, py, cs);
        return;
    }

    // 计算当前帧索引
    const state = _ensureAnimState(actorId || charId, dir);
    if (state.idle === isMoving) {
        state.frame = 0;
        state.lastTick = Date.now();
    }
    state.idle = !isMoving;
    state.playing = isMoving;
    const frameIndex = frames[Math.floor(state.frame) % frames.length];
    const frameRow = dirData.row;

    // 消除洋红色背景 (品红色 = #FF00FF)
    ctx.save();
    ctx.globalCompositeOperation = "source-over";

    // 角色缩放
    const charDef = CHARACTER_DEFS[charId];
    const charScale = (charDef?.scale ?? 1.0) * (config.characterScale ?? 1.0);
    const cleanFrame = _sanitizeSpriteFrame(charId, img, config, frameIndex);
    const targetHeight = cs * 1.52 * charScale;
    const footY = py + cs * 0.48;
    if (!_drawNormalizedSpriteFrame(ctx, cleanFrame, px, footY, targetHeight, { pad: 2 })) {
        _drawFallbackCharacter(ctx, charId, px, py, cs);
    }
    ctx.restore();
}

function _drawFallbackCharacter(ctx, charId, px, py, cs) {
    const def = CHARACTER_DEFS[_resolveCharId(charId)] || { color: "#58a6ff", accentColor: "#a5d6ff" };
    const r = cs * 0.35;
    ctx.save();
    ctx.fillStyle = def.color;
    ctx.strokeStyle = def.accentColor;
    ctx.lineWidth = Math.max(1.4, cs * 0.08);
    ctx.beginPath();
    ctx.arc(px, py - cs * 0.05, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // 眼睛
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.arc(px - r * 0.25, py - cs * 0.12, r * 0.14, 0, Math.PI * 2);
    ctx.arc(px + r * 0.25, py - cs * 0.12, r * 0.14, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
}

function tickCharacterAnimations() {
    // No-op: animation frame logic is now fully contained in _drawCharacterSprite
    // to avoid race conditions between draw and tick updating the same state
}

// 记录每玩家最近移动时间（用于判断 idle vs walk）
const _playerLastMoveTime = {};

function updatePlayerMoveTime(username) {
    _playerLastMoveTime[username] = Date.now();
}

function updateTrackedPlayerMovement(previousPlayers, nextPlayers) {
    Object.entries(nextPlayers || {}).forEach(([name, nextPos]) => {
        const previousPos = previousPlayers && previousPlayers[name];
        if (!previousPos || !nextPos) return;
        const dr = Math.sign(nextPos[0] - previousPos[0]);
        const dc = Math.sign(nextPos[1] - previousPos[1]);
        if (dr === 0 && dc === 0) return;
        _playerDirections[name] = _directionFromDelta(dr, dc) || _playerDirections[name] || "S";
        updatePlayerMoveTime(name);
    });
}

// ══════════════════════════════════════════════════════════════
//  角色选择界面
// ══════════════════════════════════════════════════════════════

function showCharacterSelectModal() {
    const modal = document.getElementById("char-select-modal");
    if (!modal) {
        console.warn("[CharSelect] Modal element #char-select-modal not found");
        return;
    }
    renderCharacterSelect();
    modal.style.display = "flex";
}

function closeCharacterSelectModal() {
    const modal = document.getElementById("char-select-modal");
    if (modal) modal.style.display = "none";
}

function renderCharacterSelect() {
    const grid = document.getElementById("char-select-grid");
    if (!grid) return;

    const selectable = Object.values(CHARACTER_DEFS).filter(char => char !== null && char.id != null);
    grid.innerHTML = selectable.map(char => {
        const isSelected = gameState.selectedCharacter === char.id;
        const isPlaceholder = char.status === "placeholder";
        const genderIcon = char.id === "orin" ? "♂" : "♀";
        return `
            <div class="char-card ${isSelected ? 'char-selected' : ''} ${isPlaceholder ? 'char-placeholder' : ''}"
                 onclick="onCharCardClick('${char.id}')"
                 data-char-id="${char.id}">
                <div class="char-portrait-wrap">
                    <canvas class="char-portrait-canvas" data-char-id="${char.id}"
                            width="96" height="96"></canvas>
                    <div class="char-portrait-placeholder" data-char-id="${char.id}">
                        <span class="char-portrait-icon">${isPlaceholder ? '⏳' : genderIcon}</span>
                        ${isPlaceholder ? '<span class="char-portrait-label">即将推出</span>' : ''}
                    </div>
                </div>
                <div class="char-info">
                    <div class="char-name">${char.name} <span class="char-name-zh">${char.nameZh}</span></div>
                    <div class="char-tagline">${char.tagline}</div>
                    <div class="char-skill">
                        <span class="char-skill-icon">${char.skill.icon}</span>
                        <span>${char.skill.name}</span>
                        <span class="char-skill-desc">${char.skill.desc}</span>
                    </div>
                </div>
                <div class="char-select-indicator">${isSelected ? '✓ 已选择' : (isPlaceholder ? '占位' : '选择')}</div>
            </div>
        `;
    }).join("");

    // 异步绘制角色预览
    setTimeout(() => {
        selectable.forEach(char => drawCharPortraitPreview(char.id));
    }, 50);
}

function drawCharPortraitPreview(charId) {
    const canvas = document.querySelector(`.char-portrait-canvas[data-char-id="${charId}"]`);
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const img = _getSpriteImage(charId);
    const config = _getSpriteConfig(charId);

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (img && config) {
        const dir = "S";
        const dirData = config.directions[dir];
        if (dirData) {
            const frames = dirData.idle;
            const frameIndex = frames[0];
            const cx = canvas.width / 2;
            const cy = canvas.height - 5;
            const cleanFrame = _sanitizeSpriteFrame(charId, img, config, frameIndex);
            if (_drawNormalizedSpriteFrame(ctx, cleanFrame, cx, cy, 78, { pad: 2 })) {
                // 隐藏占位符
                const placeholder = document.querySelector(`.char-portrait-placeholder[data-char-id="${charId}"]`);
                if (placeholder) placeholder.style.display = "none";
                return;
            }
        }
    }

    // 回退：绘制圆形角色
    const def = CHARACTER_DEFS[charId] || { color: "#58a6ff", accentColor: "#a5d6ff" };
    const cx = canvas.width / 2;
    const cy = canvas.height / 2 + 8;
    const r = 28;
    ctx.fillStyle = def.color;
    ctx.strokeStyle = def.accentColor;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#fff";
    ctx.beginPath();
    ctx.arc(cx - 8, cy - 5, 5, 0, Math.PI * 2);
    ctx.arc(cx + 8, cy - 5, 5, 0, Math.PI * 2);
    ctx.fill();
}

function onCharCardClick(charId) {
    const def = CHARACTER_DEFS[charId];
    if (!def || def === null) return;

    // 占位角色不能选择
    if (def.status === "placeholder") {
        showToast(`「${def.name}」角色资源正在准备中，暂不可选`, "info");
        return;
    }

    gameState.selectedCharacter = charId;
    playerStats.activeCharacter = charId;
    saveStats();

    // 等待房间内由服务端权威同步角色；大厅选择会在创建/加入房间时携带。
    if (socket && currentUser && currentRoom) {
        socket.emit("select_character", { character_id: charId });
    }

    // 预加载该角色精灵
    loadCharacterSprite(charId);

    renderCharacterSelect();
    showToast(`已选择角色：${def.name}`, "success");
}

function confirmCharacterSelect() {
    const charId = _resolvePlayableCharacterId(gameState.selectedCharacter);
    const def = CHARACTER_DEFS[charId];
    if (def && def !== null) {
        showToast(`角色「${def.name}」已就绪，准备出发！`, "success");
    } else {
        showToast("角色已就绪，准备出发！", "success");
    }
    closeCharacterSelectModal();
}

// ══════════════════════════════════════════════════════════════
//  核心机关视觉系统 (Patrol Gate / Timer Wall / Goal Gate)
// ══════════════════════════════════════════════════════════════

// 机关状态常量
const MECHANISM_STATE = {
    PATROL: {
        IDLE: "idle",
        WARNING: "warning",
        MOVING: "moving",
        BLOCKED: "blocked",
    },
    TIMER: {
        VISIBLE: "visible",
        FADING: "fading",
        HIDDEN: "hidden",
    },
    GOAL: {
        LOCKED: "locked",
        READY: "ready",
        ACTIVATED: "activated",
        VICTORY: "victory",
    },
};

// 机关渲染数据
const _mechanismRender = {
    patrolGates: [],   // [{r, c, state, direction, phase}]
    goalGate: null,   // {r, c, state, pulsePhase}
    timerWalls: [],   // [{cells, state, fadeProgress}]
};

let _mechAnimFrame = null;

function startMechanismAnimLoop() {
    stopMechanismAnimLoop();
    function loop() {
        tickMechanismAnimations();
        _mechAnimFrame = requestAnimationFrame(loop);
    }
    loop();
}

function stopMechanismAnimLoop() {
    if (_mechAnimFrame) {
        cancelAnimationFrame(_mechAnimFrame);
        _mechAnimFrame = null;
    }
}

function tickMechanismAnimations() {
    const now = Date.now();

    // Patrol Gate 动画
    _mechanismRender.patrolGates.forEach(gate => {
        gate.phase = (gate.phase + 0.02) % 1.0;
        // 根据状态更新
        if (gate.state === MECHANISM_STATE.PATROL.WARNING) {
            gate.warningPulse = (gate.warningPulse || 0) + 0.1;
        }
    });

    // Goal Gate 动画
    if (_mechanismRender.goalGate) {
        _mechanismRender.goalGate.pulsePhase = (_mechanismRender.goalGate.pulsePhase + 0.03) % 1.0;
    }

    // Timer Wall 动画
    _mechanismRender.timerWalls.forEach(tw => {
        if (tw.state === MECHANISM_STATE.TIMER.FADING) {
            tw.fadeProgress = Math.min(1.0, (tw.fadeProgress || 0) + 0.025);
        }
    });
}

function initMechanismsFromMaze() {
    _mechanismRender.patrolGates = [];
    _mechanismRender.goalGate = null;
    _mechanismRender.timerWalls = [];

    if (!gameState.maze) return;

    // 初始化 Goal Gate
    _mechanismRender.goalGate = {
        r: gameState.maze.end[0],
        c: gameState.maze.end[1],
        state: MECHANISM_STATE.GOAL.LOCKED,
        pulsePhase: 0,
    };

    // 初始化 Patrol Gates（从动态障碍物位置）
    (gameState.obstacles || []).forEach((obs, idx) => {
        _mechanismRender.patrolGates.push({
            r: obs[0],
            c: obs[1],
            state: MECHANISM_STATE.PATROL.IDLE,
            direction: gameState.obstacleDirections?.[idx] || [0, 0],
            phase: Math.random(),
            warningPulse: 0,
        });
    });

    // 初始化 Timer Walls
    (gameState.timerWalls || []).forEach(wall => {
        _mechanismRender.timerWalls.push({
            cells: wall,
            state: gameState.timerWallsVisible
                ? MECHANISM_STATE.TIMER.VISIBLE
                : MECHANISM_STATE.TIMER.HIDDEN,
            fadeProgress: 0,
        });
    });
}

function updateMechanismStates() {
    // 根据障碍物更新 Patrol Gate 状态
    const obsMap = new Map();
    (gameState.obstacles || []).forEach((obs, idx) => {
        obsMap.set(`${obs[0]},${obs[1]}`, idx);
    });

    _mechanismRender.patrolGates.forEach(gate => {
        const key = `${gate.r},${gate.c}`;
        if (obsMap.has(key)) {
            gate.state = MECHANISM_STATE.PATROL.MOVING;
        } else {
            gate.state = MECHANISM_STATE.PATROL.IDLE;
        }
    });

    // Timer Wall 状态
    _mechanismRender.timerWalls.forEach(tw => {
        if (gameState.timerWallsVisible) {
            if (tw.state === MECHANISM_STATE.TIMER.HIDDEN) {
                tw.state = MECHANISM_STATE.TIMER.VISIBLE;
                tw.fadeProgress = 0;
            }
        } else {
            tw.state = MECHANISM_STATE.TIMER.FADING;
        }
    });

    // Goal Gate 状态检查（玩家靠近时）
    if (_mechanismRender.goalGate && gameState.playerPos) {
        const dr = Math.abs(gameState.playerPos[0] - _mechanismRender.goalGate.r);
        const dc = Math.abs(gameState.playerPos[1] - _mechanismRender.goalGate.c);
        if (dr <= 2 && dc <= 2) {
            _mechanismRender.goalGate.state = MECHANISM_STATE.GOAL.READY;
        } else {
            _mechanismRender.goalGate.state = MECHANISM_STATE.GOAL.LOCKED;
        }
    }
}

function drawMechanismPatrolGate(gate) {
    const gr = 2 * gate.r + 1;
    const gc = 2 * gate.c + 1;
    const x = gc * cellSize;
    const y = gr * cellSize;
    const cx = x + cellSize / 2;
    const cy = y + cellSize / 2;
    const r = cellSize * 0.38;

    ctx.save();

    switch (gate.state) {
        case MECHANISM_STATE.PATROL.IDLE:
            ctx.fillStyle = "rgba(88, 166, 255, 0.18)";
            ctx.strokeStyle = "#58a6ff";
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            // 中心点
            ctx.fillStyle = "#58a6ff";
            ctx.beginPath();
            ctx.arc(cx, cy, r * 0.25, 0, Math.PI * 2);
            ctx.fill();
            break;

        case MECHANISM_STATE.PATROL.WARNING:
            const wPulse = 0.5 + 0.5 * Math.sin(gate.warningPulse || 0);
            ctx.fillStyle = `rgba(248, 81, 73, ${0.2 + wPulse * 0.3})`;
            ctx.strokeStyle = `rgba(248, 81, 73, ${0.6 + wPulse * 0.4})`;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(cx, cy, r * (1 + wPulse * 0.2), 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            // 警告三角形
            ctx.fillStyle = "#f85149";
            ctx.font = `${cellSize * 0.55}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("⚠", cx, cy);
            break;

        case MECHANISM_STATE.PATROL.MOVING:
            // 运动状态：橙色闪烁
            const mPulse = 0.5 + 0.5 * Math.sin(gate.phase * Math.PI * 2);
            ctx.fillStyle = `rgba(245, 158, 11, ${0.25 + mPulse * 0.25})`;
            ctx.strokeStyle = `rgba(245, 158, 11, ${0.7 + mPulse * 0.3})`;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(cx, cy, r * (1 + mPulse * 0.15), 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            // 方向指示箭头
            const [ddr, ddc] = gate.direction || [0, 0];
            if (ddr !== 0 || ddc !== 0) {
                const arrowAngle = Math.atan2(ddr, ddc);
                ctx.save();
                ctx.translate(cx, cy);
                ctx.rotate(arrowAngle);
                ctx.fillStyle = "#f59e0b";
                ctx.beginPath();
                ctx.moveTo(r * 0.6, 0);
                ctx.lineTo(r * 0.2, -r * 0.3);
                ctx.lineTo(r * 0.2, r * 0.3);
                ctx.closePath();
                ctx.fill();
                ctx.restore();
            } else {
                ctx.fillStyle = "#f59e0b";
                ctx.font = `${cellSize * 0.45}px Arial`;
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.fillText("🌀", cx, cy);
            }
            break;

        case MECHANISM_STATE.PATROL.BLOCKED:
            ctx.fillStyle = "rgba(248, 81, 73, 0.35)";
            ctx.strokeStyle = "#f85149";
            ctx.lineWidth = 2.5;
            ctx.beginPath();
            ctx.arc(cx, cy, r * 1.1, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            // X 标记
            ctx.strokeStyle = "#f85149";
            ctx.lineWidth = 2;
            const xs = r * 0.5;
            ctx.beginPath();
            ctx.moveTo(cx - xs, cy - xs);
            ctx.lineTo(cx + xs, cy + xs);
            ctx.moveTo(cx + xs, cy - xs);
            ctx.lineTo(cx - xs, cy + xs);
            ctx.stroke();
            break;
    }

    ctx.restore();
}

function drawMechanismGoalGate(gate) {
    if (!gate) return;

    const gr = 2 * gate.r + 1;
    const gc = 2 * gate.c + 1;
    const x = gc * cellSize;
    const y = gr * cellSize;
    const cx = x + cellSize / 2;
    const cy = y + cellSize / 2;
    const r = cellSize * 0.42;

    ctx.save();

    const pulse = 0.6 + 0.4 * Math.sin(gate.pulsePhase * Math.PI * 2);

    switch (gate.state) {
        case MECHANISM_STATE.GOAL.LOCKED:
            // 锁定状态：蓝色锁形
            ctx.fillStyle = `rgba(88, 166, 255, ${0.15 + pulse * 0.1})`;
            ctx.strokeStyle = `rgba(88, 166, 255, ${0.5 + pulse * 0.3})`;
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = "#58a6ff";
            ctx.font = `${cellSize * 0.5}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("🔒", cx, cy);
            break;

        case MECHANISM_STATE.GOAL.READY:
            // 就绪状态：金色光晕
            const grd = ctx.createRadialGradient(cx, cy, r * 0.3, cx, cy, r * 1.3);
            grd.addColorStop(0, `rgba(250, 204, 21, ${0.4 + pulse * 0.3})`);
            grd.addColorStop(1, "rgba(250, 204, 21, 0)");
            ctx.fillStyle = grd;
            ctx.beginPath();
            ctx.arc(cx, cy, r * 1.3, 0, Math.PI * 2);
            ctx.fill();

            ctx.fillStyle = `rgba(250, 204, 21, ${0.3 + pulse * 0.3})`;
            ctx.strokeStyle = `rgba(250, 204, 21, ${0.7 + pulse * 0.3})`;
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = "#facc15";
            ctx.font = `${cellSize * 0.55}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("🚪", cx, cy);
            break;

        case MECHANISM_STATE.GOAL.ACTIVATED:
            // 激活状态：绿色强烈光晕
            const agrd = ctx.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 2);
            agrd.addColorStop(0, `rgba(34, 197, 94, ${0.6 + pulse * 0.3})`);
            agrd.addColorStop(1, "rgba(34, 197, 94, 0)");
            ctx.fillStyle = agrd;
            ctx.beginPath();
            ctx.arc(cx, cy, r * 2, 0, Math.PI * 2);
            ctx.fill();

            ctx.fillStyle = `rgba(34, 197, 94, 0.5)`;
            ctx.strokeStyle = "#22c55e";
            ctx.lineWidth = 3;
            ctx.beginPath();
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = "#fff";
            ctx.font = `bold ${cellSize * 0.55}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("✨", cx, cy);
            break;

        case MECHANISM_STATE.GOAL.VICTORY:
            // 胜利状态：彩虹光芒
            const hue = (gate.pulsePhase * 360) % 360;
            const vgrd = ctx.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 2.5);
            vgrd.addColorStop(0, `hsla(${hue}, 90%, 65%, 0.7)`);
            vgrd.addColorStop(1, "hsla(0, 0%, 0%, 0)");
            ctx.fillStyle = vgrd;
            ctx.beginPath();
            ctx.arc(cx, cy, r * 2.5, 0, Math.PI * 2);
            ctx.fill();

            ctx.fillStyle = "#fff";
            ctx.strokeStyle = `hsl(${hue}, 90%, 70%)`;
            ctx.lineWidth = 3;
            ctx.beginPath();
            ctx.arc(cx, cy, r, 0, Math.PI * 2);
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = "#000";
            ctx.font = `bold ${cellSize * 0.6}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("🏆", cx, cy);
            break;
    }

    ctx.restore();
}

function drawMechanismTimerWall(tw) {
    if (tw.state === MECHANISM_STATE.TIMER.HIDDEN) return;

    ctx.save();
    let alpha = 1.0;
    if (tw.state === MECHANISM_STATE.TIMER.FADING) {
        alpha = Math.max(0, 1.0 - tw.fadeProgress);
    }

    tw.cells.forEach(([r, c]) => {
        if (!isCellVisible(r, c)) return;
        const gr = 2 * r + 1;
        const gc = 2 * c + 1;
        const x = gc * cellSize;
        const y = gr * cellSize;

        // 橙色闪烁墙
        const pulse = 0.5 + 0.5 * Math.sin(Date.now() / 200);
        ctx.fillStyle = `rgba(245, 158, 11, ${alpha * (0.5 + pulse * 0.3)})`;
        ctx.strokeStyle = `rgba(217, 119, 6, ${alpha * (0.7 + pulse * 0.3)})`;
        ctx.lineWidth = 2;
        ctx.fillRect(x, y, cellSize, cellSize);
        ctx.strokeRect(x, y, cellSize, cellSize);

        // 警示条纹
        ctx.globalAlpha = alpha * 0.4;
        ctx.strokeStyle = "#000";
        ctx.lineWidth = 1;
        for (let i = -cellSize; i < cellSize * 2; i += cellSize * 0.3) {
            ctx.beginPath();
            ctx.moveTo(x + i, y);
            ctx.lineTo(x + i + cellSize, y + cellSize);
            ctx.stroke();
        }
        ctx.globalAlpha = 1.0;
    });

    ctx.restore();
}

// ══════════════════════════════════════════════════════════════
//  AI 调试面板
// ══════════════════════════════════════════════════════════════

function toggleAIDebugPanel() {
    gameState.aiDebug.enabled = !gameState.aiDebug.enabled;
    const panel = document.getElementById("ai-debug-panel");
    if (panel) {
        panel.style.display = gameState.aiDebug.enabled ? "block" : "none";
    }
}

function updateAIDebugPanel() {
    const panel = document.getElementById("ai-debug-panel");
    if (!panel) return;

    const dbg = gameState.aiDebug;
    const el = (id) => document.getElementById(id);

    if (el("ai-state")) el("ai-state").textContent = dbg.aiStatus;
    if (el("ai-goal")) el("ai-goal").textContent = dbg.aiGoal;
    if (el("ai-path-len")) el("ai-path-len").textContent = dbg.pathLength;
    if (el("ai-edit-ver")) el("ai-edit-ver").textContent = dbg.editVersion;
    if (el("ai-replan")) el("ai-replan").textContent = dbg.replanCount;
    if (el("ai-path-ms")) el("ai-path-ms").textContent = dbg.lastPathMs > 0 ? `${dbg.lastPathMs.toFixed(2)}ms` : "-";
}

function setAIDebugState(state, goal, pathLen, editVer, replan, pathMs) {
    gameState.aiDebug.aiStatus = state;
    gameState.aiDebug.aiGoal = goal;
    gameState.aiDebug.pathLength = pathLen;
    gameState.aiDebug.editVersion = editVer;
    gameState.aiDebug.replanCount = replan;
    gameState.aiDebug.lastPathMs = pathMs;
    updateAIDebugPanel();
}

// ══════════════════════════════════════════════════════════════
//  Three.js 最小 3D 客户端
// ══════════════════════════════════════════════════════════════

let _threeCanvas = null;
let _threeRenderer = null;
let _threeScene = null;
let _threeCamera = null;
let _threePlayerMesh = null;
let _threeWalls = [];
let _threeGoalGate = null;
let _threePatrolGates = [];
let _threeAnimId = null;

function show3DPreview() {
    if (!window.THREE) {
        showToast("Three.js 未加载，无法显示 3D 预览", "error");
        return;
    }

    const modal = document.getElementById("3d-preview-modal");
    if (!modal) {
        showToast("3D 预览模态框未找到", "error");
        return;
    }

    init3DPreview();
    modal.style.display = "flex";
}

function close3DPreview() {
    const modal = document.getElementById("3d-preview-modal");
    if (modal) modal.style.display = "none";
    dispose3DPreview();
}

function init3DPreview() {
    const container = document.getElementById("3d-canvas-container");
    if (!container || !window.THREE) return;

    dispose3DPreview();

    // 渲染器
    _threeRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    _threeRenderer.setSize(container.clientWidth, container.clientHeight);
    _threeRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    _threeRenderer.shadowMap.enabled = true;
    container.appendChild(_threeRenderer.domElement);

    // 场景
    _threeScene = new THREE.Scene();
    _threeScene.background = new THREE.Color(0x0d1117);

    // 相机
    _threeCamera = new THREE.PerspectiveCamera(60, container.clientWidth / container.clientHeight, 0.1, 1000);
    _threeCamera.position.set(0, 15, 15);
    _threeCamera.lookAt(0, 0, 0);

    // 灯光
    const ambient = new THREE.AmbientLight(0x404040, 0.8);
    _threeScene.add(ambient);
    const dirLight = new THREE.DirectionalLight(0xffffff, 1.0);
    dirLight.position.set(10, 20, 10);
    dirLight.castShadow = true;
    _threeScene.add(dirLight);
    const pointLight = new THREE.PointLight(0x58a6ff, 0.6, 50);
    pointLight.position.set(0, 10, 0);
    _threeScene.add(pointLight);

    // 迷宫几何体
    build3DMaze();

    // 动画循环
    _threeAnimId = requestAnimationFrame(_threeRenderLoop);
}

function build3DMaze() {
    if (!_threeScene || !gameState.maze) return;

    const maze = gameState.maze;
    const grid = maze.grid;
    const rows = grid.length;
    const cols = grid[0].length;
    const WALL_H = 1.2;

    // 墙体材质
    const wallMat = new THREE.MeshPhongMaterial({ color: 0x2d333b });
    const pathMat = new THREE.MeshPhongMaterial({ color: 0x161b22 });
    const startMat = new THREE.MeshPhongMaterial({ color: 0x238636, emissive: 0x1a5c28 });
    const endMat = new THREE.MeshPhongMaterial({ color: 0xfacc15, emissive: 0x7c5e10 });

    // 地面
    const floorGeo = new THREE.PlaneGeometry(cols, rows);
    const floorMesh = new THREE.Mesh(floorGeo, pathMat);
    floorMesh.rotation.x = -Math.PI / 2;
    floorMesh.position.set(cols / 2 - 0.5, 0, rows / 2 - 0.5);
    floorMesh.receiveShadow = true;
    _threeScene.add(floorMesh);

    // 墙体
    for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
            if (grid[r][c] === 1) {
                const geo = new THREE.BoxGeometry(1, WALL_H, 1);
                const mesh = new THREE.Mesh(geo, wallMat);
                mesh.position.set(c, WALL_H / 2, r);
                mesh.castShadow = true;
                mesh.receiveShadow = true;
                _threeScene.add(mesh);
                _threeWalls.push(mesh);
            }
        }
    }

    // 起点
    const [sr, sc] = maze.start;
    const startGeo = new THREE.BoxGeometry(0.8, 0.1, 0.8);
    const startMesh = new THREE.Mesh(startGeo, startMat);
    startMesh.position.set(sc, 0.06, sr);
    _threeScene.add(startMesh);

    // 终点
    const [er, ec] = maze.end;
    const endGeo = new THREE.BoxGeometry(0.8, 0.1, 0.8);
    const endMesh = new THREE.Mesh(endGeo, endMat);
    endMesh.position.set(ec, 0.06, er);
    _threeScene.add(endMesh);
    _threeGoalGate = endMesh;

    // 玩家方块
    const playerGeo = new THREE.BoxGeometry(0.6, 0.8, 0.6);
    const playerMat = new THREE.MeshPhongMaterial({ color: 0x58a6ff, emissive: 0x1a3a5c });
    _threePlayerMesh = new THREE.Mesh(playerGeo, playerMat);
    _threePlayerMesh.castShadow = true;

    if (gameState.playerPos) {
        _threePlayerMesh.position.set(gameState.playerPos[1], 0.4, gameState.playerPos[0]);
    } else {
        _threePlayerMesh.position.set(sc, 0.4, sr);
    }
    _threeScene.add(_threePlayerMesh);

    // 障碍物 (Patrol Gates)
    (gameState.obstacles || []).forEach(obs => {
        const geo = new THREE.SphereGeometry(0.3, 16, 16);
        const mat = new THREE.MeshPhongMaterial({ color: 0xf85149, emissive: 0x5c1010 });
        const mesh = new THREE.Mesh(geo, mat);
        mesh.position.set(obs[1], 0.3, obs[0]);
        mesh.castShadow = true;
        _threeScene.add(mesh);
        _threePatrolGates.push(mesh);
    });

    // 相机初始位置（俯视）
    const cx = cols / 2 - 0.5;
    const cz = rows / 2 - 0.5;
    _threeCamera.position.set(cx, Math.max(rows, cols) * 0.9, cz);
    _threeCamera.lookAt(cx, 0, cz);
}

function _threeRenderLoop() {
    if (!_threeRenderer || !_threeScene || !_threeCamera) return;

    // 更新玩家位置
    if (_threePlayerMesh && gameState.playerPos) {
        const targetX = gameState.playerPos[1];
        const targetZ = gameState.playerPos[0];
        _threePlayerMesh.position.x += (targetX - _threePlayerMesh.position.x) * 0.15;
        _threePlayerMesh.position.z += (targetZ - _threePlayerMesh.position.z) * 0.15;

        // 上下浮动
        _threePlayerMesh.position.y = 0.4 + Math.sin(Date.now() / 300) * 0.05;
    }

    // 旋转障碍物
    _threePatrolGates.forEach((mesh, i) => {
        mesh.rotation.y += 0.02 * (i % 2 === 0 ? 1 : -1);
    });

    // Goal Gate 脉冲
    if (_threeGoalGate) {
        const scale = 1 + 0.05 * Math.sin(Date.now() / 500);
        _threeGoalGate.scale.set(scale, 1, scale);
    }

    _threeRenderer.render(_threeScene, _threeCamera);
    _threeAnimId = requestAnimationFrame(_threeRenderLoop);
}

function update3DPlayerPosition(r, c) {
    if (_threePlayerMesh) {
        _threePlayerMesh.position.set(c, 0.4, r);
    }
}

function dispose3DPreview() {
    if (_threeAnimId) {
        cancelAnimationFrame(_threeAnimId);
        _threeAnimId = null;
    }
    if (_threeRenderer) {
        _threeRenderer.dispose();
        const container = document.getElementById("3d-canvas-container");
        if (container && _threeRenderer.domElement) {
            container.removeChild(_threeRenderer.domElement);
        }
        _threeRenderer = null;
    }
    _threeScene = null;
    _threeCamera = null;
    _threePlayerMesh = null;
    _threeWalls = [];
    _threePatrolGates = [];
    _threeGoalGate = null;
}

// ══════════════════════════════════════════════════════════════
//  init()
// ══════════════════════════════════════════════════════════════

function init() {
    applyLobbyTheme(localStorage.getItem("mazeLobbyTheme") || settings.lobbyTheme || "classic");
    canvas = document.getElementById("game-canvas");
    ctx = canvas.getContext("2d");

    canvas.addEventListener('click', handleCanvasClick);
    document.body.addEventListener("pointerdown", startAmbientMusicOnce, { once: true });
    startAuthParticles();

    const savedUser = localStorage.getItem("mazeUser");
    if (savedUser) {
        currentUser = JSON.parse(savedUser);
        reloadUserProgress();
        connectSocket();
    } else {
        showAuth();
    }
    switchTab("login");

    renderThemeGrid();
    renderAchievementsList();
    renderShop();
    renderChatEmojiPanel();
    renderRoomChatEmojiPanel();
    renderEmoteWheel();
    updateMyAchievements();
    updateWalletUI();

    // 预加载所有角色精灵（异步，不阻塞初始化）
    preloadAllCharacterSprites();

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("keyup", handleKeyUp);
    window.addEventListener("resize", handleViewportResize);
    applyLobbyLayoutState();
    applyGameLayoutState();
    applyRoomLayoutState();
}

function startAmbientMusicOnce() {
    if (settings.musicEnabled !== false && (settings.bgmPreset || "calm") !== "off") {
        musicSystem.playPreset(settings.bgmPreset || "calm");
    }
}

function startAuthParticles() {
    const particleCanvas = document.getElementById("auth-particles");
    if (!particleCanvas) return;
    const pctx = particleCanvas.getContext("2d");
    const resize = () => {
        particleCanvas.width = particleCanvas.clientWidth * window.devicePixelRatio;
        particleCanvas.height = particleCanvas.clientHeight * window.devicePixelRatio;
        authParticles = Array.from({ length: 78 }, () => ({
            x: Math.random() * particleCanvas.width,
            y: Math.random() * particleCanvas.height,
            r: (Math.random() * 2.4 + 0.7) * window.devicePixelRatio,
            vx: (Math.random() - 0.5) * 0.35 * window.devicePixelRatio,
            vy: (Math.random() - 0.5) * 0.35 * window.devicePixelRatio,
            hue: 175 + Math.random() * 80,
            pulse: Math.random() * Math.PI * 2,
        }));
    };
    resize();
    window.addEventListener("resize", resize);

    const draw = () => {
        pctx.clearRect(0, 0, particleCanvas.width, particleCanvas.height);
        const t = Date.now() / 900;
        authParticles.forEach((p, i) => {
            p.x += p.vx + Math.sin(t + i) * 0.08;
            p.y += p.vy + Math.cos(t * 0.8 + i) * 0.08;
            if (p.x < -20) p.x = particleCanvas.width + 20;
            if (p.x > particleCanvas.width + 20) p.x = -20;
            if (p.y < -20) p.y = particleCanvas.height + 20;
            if (p.y > particleCanvas.height + 20) p.y = -20;

            const glow = 0.35 + Math.sin(t + p.pulse) * 0.25;
            const grd = pctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r * 6);
            grd.addColorStop(0, `hsla(${p.hue}, 95%, 68%, ${0.75 + glow * 0.2})`);
            grd.addColorStop(1, `hsla(${p.hue}, 95%, 55%, 0)`);
            pctx.fillStyle = grd;
            pctx.beginPath();
            pctx.arc(p.x, p.y, p.r * 6, 0, Math.PI * 2);
            pctx.fill();
        });

        for (let i = 0; i < authParticles.length; i++) {
            for (let j = i + 1; j < authParticles.length; j++) {
                const a = authParticles[i], b = authParticles[j];
                const dx = a.x - b.x, dy = a.y - b.y;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist < 120 * window.devicePixelRatio) {
                    pctx.strokeStyle = `rgba(88, 166, 255, ${0.12 * (1 - dist / (120 * window.devicePixelRatio))})`;
                    pctx.lineWidth = window.devicePixelRatio;
                    pctx.beginPath();
                    pctx.moveTo(a.x, a.y);
                    pctx.lineTo(b.x, b.y);
                    pctx.stroke();
                }
            }
        }
        authParticleFrame = requestAnimationFrame(draw);
    };
    cancelAnimationFrame(authParticleFrame);
    draw();
}

function showAuth() {
    document.getElementById("auth-panel").style.display = "flex";
    document.getElementById("lobby-panel").style.display = "none";
    document.getElementById("game-panel").style.display = "none";
    switchTab("login");
}

function showLobby() {
    document.getElementById("auth-panel").style.display = "none";
    document.getElementById("lobby-panel").style.display = "block";
    document.getElementById("game-panel").style.display = "none";
    document.getElementById("current-user-name").textContent = currentUser;
    updateWalletUI();
}

function switchTab(tab) {
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.querySelector(`.tab-btn[onclick="switchTab('${tab}')"]`).classList.add("active");
    document.getElementById("tab-login").style.display = tab === "login" ? "block" : "none";
    document.getElementById("tab-register").style.display = tab === "register" ? "block" : "none";
}

async function doLogin() {
    const user = document.getElementById("login-user").value.trim();
    const pass = document.getElementById("login-pass").value;

    if (!user || !pass) {
        showAuthMsg("请填写用户名和密码", "error");
        return;
    }

    try {
        const res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: user, password: pass })
        });
        const data = await res.json();

        if (data.ok) {
            currentUser = user;
            localStorage.setItem("mazeUser", JSON.stringify(user));

            // DB authoritative: load player data
            if (data.player_data) {
                const pd = data.player_data;
                // Always store revision for optimistic concurrency
                playerStats.revision = pd.revision || 0;
                if (!pd.migrated) {
                    // One-time migration from localStorage
                    await migrateLocalStorageToDB(user);
                } else {
                    // DB is authoritative
                    playerStats.coins = pd.coins || 0;
                    playerStats.activeSkin = pd.active_skin || "default";
                    playerAchievements = pd.achievements || [];
                    playerStats.totalWins = pd.total_wins || 0;
                    playerStats.totalSteps = pd.total_steps || 0;
                    playerStats.gamesPlayed = pd.games_played || 0;
                    playerStats.bestTime = pd.best_time;
                    if (pd.inventory && pd.inventory.length > 0) {
                        playerStats.inventory = pd.inventory;
                    }
                    saveStats();
                    saveAchievements();
                    updateWalletUI();
                    renderShop();
                    renderInventory();
                }
            }

            reloadUserProgress();
            connectSocket();
            showAuthMsg("登录成功！", "success");
        } else {
            showAuthMsg(data.msg, "error");
        }
    } catch (e) {
        showAuthMsg("网络错误，请稍后重试", "error");
    }
}

async function migrateLocalStorageToDB(username) {
    try {
        const res = await fetch("/api/player/migrate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                coins: playerStats.coins || 0,
                active_skin: playerStats.activeSkin || "default",
                total_steps: playerStats.totalSteps || 0,
                games_played: playerStats.gamesPlayed || 0,
                inventory: playerStats.inventory || [],
                achievements: playerAchievements || [],
            })
        });
        const data = await res.json();
        if (data.ok) {
            showToast("数据已迁移到云端", "success");
        }
    } catch (e) {
        console.warn("Migration failed:", e);
    }
}

async function doRegister() {
    const user = document.getElementById("reg-user").value.trim();
    const pass = document.getElementById("reg-pass").value;

    if (!user || !pass) {
        showAuthMsg("请填写用户名和密码", "error");
        return;
    }

    try {
        const res = await fetch("/api/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: user, password: pass })
        });
        const data = await res.json();

        if (data.ok) {
            showAuthMsg("注册成功！请登录", "success");
            switchTab("login");
        } else {
            showAuthMsg(data.msg, "error");
        }
    } catch (e) {
        showAuthMsg("网络错误，请稍后重试", "error");
    }
}

function showAuthMsg(msg, type) {
    const box = document.getElementById("auth-msg");
    box.textContent = msg;
    box.className = `msg-box ${type}`;
    box.style.display = "block";
}

function doLogout() {
    saveStats();
    saveAchievements();
    fetch("/api/logout", { method: "POST" }).catch((error) => {
        console.warn("Server logout failed:", error);
    });
    localStorage.removeItem("mazeUser");
    currentUser = null;
    reloadUserProgress();
    if (socket) socket.disconnect();
    showAuth();
    showToast("已退出登录");
}

function connectSocket() {
    socket = io(SERVER_URL, { transports: ["polling", "websocket"] });

    socket.on("connect", () => {
        socket.emit("join_lobby", { client_type: "web" });
        showLobby();
        loadLeaderboard();
        soundSystem.init();
    });

    socket.on("lobby_ready", () => {
        // 数据由后续 user_list / room_list / leaderboard_update 事件推送
    });

    socket.on("user_list", renderUserList);
    socket.on("room_list", renderRoomList);
    socket.on("leaderboard_update", renderLeaderboard);
    socket.on("joined_room", handleJoinedRoom);
    socket.on("left_room", handleLeftRoom);
    socket.on("room_update", handleRoomUpdate);
    socket.on("game_start", handleGameStart);
    socket.on("game_state", handleGameState);
    socket.on("game_update", handleGameUpdate);
    socket.on("move_rejected", handleMoveRejected);
    socket.on("game_end", handleGameEnd);
    socket.on("game_paused", handleGamePaused);
    socket.on("game_emote", handleGameEmote);
    socket.on("maze_edit_locked", handleMazeEditLocked);
    socket.on("maze_edit_applied", handleMazeEditApplied);
    socket.on("maze_edit_conflict", handleMazeEditConflict);
    socket.on("maze_sync_response", handleMazeSyncResponse);
    socket.on("timer_walls_state", handleTimerWallsState);
    socket.on("chat_msg", (data) => {
        handleChatMsg(data);
        // 如果房间视图可见，也更新它
        const roomView = document.getElementById("room-view");
        if (roomView && roomView.style.display !== "none") {
            const rvChatBox = document.getElementById("rv-chat-box");
            if (rvChatBox) {
                const time = data.time || new Date().toLocaleTimeString();
                const msg = document.createElement("div");
                msg.className = "chat-message";
                msg.innerHTML = `
                    <span class="chat-time">${escapeHtml(time)}</span>
                    <span class="chat-user ${data.user === currentUser ? 'is-me' : ''}">${escapeHtml(data.user)}:</span>
                    <span class="chat-text">${escapeHtml(data.msg)}</span>
                `;
                rvChatBox.appendChild(msg);
                rvChatBox.scrollTop = rvChatBox.scrollHeight;
            }
        }
    });
    socket.on("item_collected", handleItemCollected);
    socket.on("shield_used", handleShieldUsed);
    socket.on("game_reset", handleGameReset);
    socket.on("garden_star_result", handleGardenStarResult);
    socket.on("room_scene_position", handleRoomScenePosition);
    socket.on("room_scene_action", handleRoomSceneAction);
    socket.on("player_skin_update", handlePlayerSkinUpdate);
    socket.on("character_updated", handleCharacterUpdated);
    socket.on("character_rejected", (data) => showToast(data.reason || "角色切换失败", "error"));
    socket.on("error", (data) => showToast(data.msg, "error"));

    socket.on("disconnect", () => {
        showToast("与服务器断开连接", "error");
    });
}

function renderUserList(users) {
    const list = document.getElementById("user-list");
    const count = document.getElementById("online-count");

    if (!users || users.length === 0) {
        list.innerHTML = "<li class='empty'>暂无在线用户</li>";
        count.textContent = "0";
        return;
    }

    count.textContent = users.length;
    list.innerHTML = users.map(u => `
        <li class="${u === currentUser ? 'current-user' : ''}">
            ${u === currentUser ? '🟢 ' : ''}${u}
            ${u === currentUser ? ' (你)' : ''}
        </li>
    `).join("");
}

function renderRoomList(rooms) {
    const list = document.getElementById("room-list");
    latestRooms = Array.isArray(rooms) ? rooms : [];

    if (!rooms || rooms.length === 0) {
        list.innerHTML = "<div class='empty-hint'>暂无房间，来创建第一个吧！</div>";
        return;
    }

    const modeMeta = {
        "普通模式": { key: "mode-normal", icon: "🏃", label: "普通" },
        "黑暗模式": { key: "mode-dark", icon: "🌑", label: "黑暗" },
        "限时挑战": { key: "mode-race", icon: "⏱", label: "限时" },
        "黑暗+限时": { key: "mode-darkrace", icon: "🌑⏱", label: "黑暗+限时" },
        "动态迷宫": { key: "mode-dynamic", icon: "🌀", label: "动态" },
    };

    function modeBadge(mode) {
        const m = modeMeta[mode];
        if (m) return `<span class="mode-badge ${m.key}">${m.icon} ${m.label}</span>`;
        return "";
    }

    function dynamicBadge(cfg) {
        if (!cfg.dynamic || cfg.dynamic === "none") return "";
        const label = cfg.dynamic === "obstacle" ? "动态障碍" :
                      cfg.dynamic === "timer" ? "计时墙" :
                      cfg.dynamic === "both" ? "障碍+计时" : "";
        if (!label) return "";
        return `<span class="dynamic-badge active-dynamic">⚡ ${label}</span>`;
    }

    function algoLabel(algo) {
        const short = { "DFS 深度优先搜索": "DFS", "随机 Prim 算法": "Prim", "递归分割算法": "递归分割" };
        return short[algo] || algo;
    }

    const currentRoomId = currentRoom?.id || null;
    list.innerHTML = rooms.map(r => {
        const hasCurrentUser = Array.isArray(r.players) && r.players.includes(currentUser);
        const isCurrentRoom = currentRoomId ? currentRoomId === r.id : hasCurrentUser;
        const isWaiting = r.status === "等待中";
        const canJoin = isWaiting && !isCurrentRoom;
        const maxP = (r.config.max_players != null) ? r.config.max_players : 4;
        return `
        <div class="room-card" data-id="${r.id}">
            <div class="room-card-header">
                <span class="room-card-name">${r.name}</span>
                <div class="room-card-badges">
                    ${modeBadge(r.config.mode)}
                    ${dynamicBadge(r.config)}
                    <span class="badge ${isWaiting ? 'badge-green' : 'badge-yellow'}">${r.status}</span>
                </div>
            </div>
            <div class="room-card-info">
                <div><span class="info-icon">📐</span> ${r.config.rows}×${r.config.cols}</div>
                <div><span class="info-icon">🧩</span> ${algoLabel(r.config.algorithm)}</div>
                <div><span class="info-icon">👑</span> ${r.host}</div>
                <div><span class="player-count">👥 ${r.players.length}/${maxP}</span></div>
            </div>
            <button class="btn-primary btn-sm" onclick="joinRoom('${r.id}')"
                ${canJoin ? '' : 'disabled'}>
                ${isCurrentRoom ? '已在房间' : isWaiting ? '加入/切换' : '进行中'}
            </button>
        </div>`;
    }).join("");
}

function renderLeaderboard(leaderboard) {
    const tbody = document.getElementById("lb-body");

    if (!leaderboard || leaderboard.length === 0) {
        tbody.innerHTML = "<tr><td colspan='4'>暂无数据</td></tr>";
        return;
    }

    tbody.innerHTML = leaderboard.map((entry, i) => `
        <tr class="${entry.username === currentUser ? 'current-user' : ''}">
            <td>${i + 1}</td>
            <td>${entry.username}</td>
            <td>${entry.best_time.toFixed(2)}</td>
            <td>${entry.wins}</td>
        </tr>
    `).join("");
}

async function loadLeaderboard() {
    try {
        const res = await fetch("/api/leaderboard");
        const data = await res.json();
        renderLeaderboard(data);
    } catch (e) {}
}

function onLbFilterChange() {
    const mode = document.getElementById("lb-mode-filter").value;
    const url = mode ? `/api/leaderboard?mode=${encodeURIComponent(mode)}` : "/api/leaderboard";
    fetch(url).then(r => r.json()).then(renderLeaderboard).catch(() => {});
}

function toggleCreateForm() {
    const form = document.getElementById("create-form");
    form.style.display = form.style.display === "none" ? "block" : "none";
}

function onModeChange() {
    const mode = document.getElementById("r-mode").value;
    const timeRow = document.getElementById("time-row");
    timeRow.style.display = mode.includes("限时") ? "block" : "none";
}

function createRoom() {
    const name         = document.getElementById("r-name").value.trim() || `${currentUser}的房间`;
    const rows         = parseInt(document.getElementById("r-rows").value);
    const cols         = parseInt(document.getElementById("r-cols").value);
    const algo         = document.getElementById("r-algo").value;
    const mode         = document.getElementById("r-mode").value;
    const timeLimit    = mode.includes("限时") ? parseInt(document.getElementById("r-time").value) : null;
    const dynamic      = document.getElementById("r-dynamic").value;
    const extraPass    = parseInt(document.getElementById("r-extra-passages").value) || 0;
    const botCount     = parseInt(document.getElementById("r-bot-count")?.value) || 0;
    const botDiff      = document.getElementById("r-bot-difficulty")?.value || "normal";

    socket.emit("create_room", {
        name, rows, cols, algorithm: algo, mode,
        time_limit: timeLimit, dynamic, extra_passages: extraPass,
        skin: playerStats.activeSkin || "default",
        character_id: _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria"),
        bot_count: botCount,
        bot_difficulty: botDiff,
    });
    soundSystem.playJoin();
}

function joinRoom(roomId) {
    const myRoomId = currentRoom?.id;
    if (myRoomId === roomId) return;
    if (myRoomId) {
        if (!confirm("确定要离开当前房间并切换到「" +
            (document.querySelector(`.room-card[data-id="${roomId}"] .room-card-name`)?.textContent || roomId)
            + "」吗？")) {
            return;
        }
    }
    socket.emit("join_room_req", {
        room_id: roomId,
        skin: playerStats.activeSkin || "default",
        character_id: _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria"),
    });
    soundSystem.playJoin();
}

function leaveRoom() {
    if (!currentRoom) return;
    socket.emit("leave_room_req", {});
    soundSystem.playLeave();
}

function handleJoinedRoom(room) {
    currentRoom = room;
    isHost = room.host === currentUser;
    if (latestRooms.length) {
        renderRoomList(latestRooms);
    }

    // 创建/加入房间成功后自动折叠创建面板
    const createForm = document.getElementById("create-form");
    if (createForm) createForm.style.display = "none";

    // 如果房间还没开始游戏，显示房间大视图
    if (room.game_state !== "playing") {
        // 同步玩家皮肤
        if (room.player_skins) {
            gameState.playerSkins = { ...gameState.playerSkins, ...room.player_skins };
        }
        if (room.player_characters) {
            gameState.playerCharacters = { ...gameState.playerCharacters, ...room.player_characters };
        }
        hideRoomView();
        lobbySidebarCollapsed = false;
        localStorage.setItem("mazeLobbySidebarCollapsed", "0");
        applyLobbyLayoutState();
        document.getElementById("no-room").style.display = "none";
        document.getElementById("room-detail").style.display = "block";
    } else {
        // 游戏已经开始，使用原有大厅界面
        document.getElementById("no-room").style.display = "none";
        document.getElementById("room-detail").style.display = "block";
    }

    updateRoomDetail();
    showToast(`已加入房间「${room.name}」`);
}

function handleLeftRoom(data) {
    currentRoom = null;
    isHost = false;
    if (latestRooms.length) {
        renderRoomList(latestRooms);
    }

    // 隐藏房间大视图
    hideRoomView();

    document.getElementById("no-room").style.display = "block";
    document.getElementById("room-detail").style.display = "none";
    // 若游戏面板还在，一并收起
    if (document.getElementById("game-panel").style.display !== "none") {
        document.getElementById("game-panel").style.display = "none";
        document.getElementById("lobby-panel").style.display = "block";
    }
    showToast("已离开房间");
}

function handleRoomUpdate(room) {
    if (!currentRoom || room.id !== currentRoom.id) return;
    currentRoom = room;
    if (room.player_characters) {
        gameState.playerCharacters = { ...gameState.playerCharacters, ...room.player_characters };
    }
    updateRoomDetail();

    // 如果房间大视图可见，同步更新
    const roomView = document.getElementById("room-view");
    if (roomView && roomView.style.display !== "none") {
        // 同步玩家皮肤
        if (room.player_skins) {
            gameState.playerSkins = { ...gameState.playerSkins, ...room.player_skins };
        }
        if (room.player_characters) {
            gameState.playerCharacters = { ...gameState.playerCharacters, ...room.player_characters };
        }
        updateRoomView(room);

        // 如果游戏开始了，切换到游戏界面
        if (room.game_state === "playing") {
            hideRoomView();
        }
    }
}

function updateWaitingMiniStatus() {
    const statusEls = document.querySelectorAll(".waiting-mini-status");
    if (!statusEls.length || !currentRoom) return;
    const collectible = document.getElementById("garden-collectible-star");
    clearTimeout(gardenStarStatusTimer);
    if (currentRoom.game_state && currentRoom.game_state !== "waiting") {
        statusEls.forEach(el => { el.textContent = "本局已经开始，回来后再收集星光"; });
        if (collectible) collectible.hidden = true;
        return;
    }
    const remaining = Math.ceil(Math.max(0, waitingMiniCooldownUntil - Date.now()) / 1000);
    const statusText = remaining > 0
        ? `星光凝聚中，${remaining} 秒后可再次收集`
        : gardenStarPending ? "正在确认这颗星光..." : "收集星光可以获得少量金币";
    statusEls.forEach(el => { el.textContent = statusText; });
    if (collectible) {
        collectible.hidden = remaining > 0;
        collectible.disabled = gardenStarPending;
    }
    if (remaining > 0) {
        gardenStarStatusTimer = setTimeout(updateWaitingMiniStatus, 1000);
    }
}

function renderWaitingRoomScene() {
    const scene = document.getElementById("waiting-room-scene");
    if (!scene || !currentRoom) return;
    const players = currentRoom.players || [];
    const spots = [
        { left: 14, top: 58 }, { left: 34, top: 46 }, { left: 55, top: 60 },
        { left: 76, top: 48 }, { left: 24, top: 78 }, { left: 66, top: 80 },
    ];

    // 计算当前金币数量
    const coinCount = playerStats.coins || 0;

    scene.innerHTML = `
        <!-- 金币计数器 -->
        <div class="room-coin-counter">
            <span class="coin-icon">🪙</span>
            <span class="coin-count" id="scene-coin-count">${coinCount}</span>
        </div>

        <!-- 室内区域 -->
        <div class="waiting-room-indoor">
            <div class="room-window"></div>
            <div class="room-sofa"></div>
            <div class="room-table"></div>
        </div>

        <!-- 室外区域 -->
        <div class="waiting-room-outdoor">
            <div class="room-cloud room-cloud-1"></div>
            <div class="room-cloud room-cloud-2"></div>
            <div class="room-sun"></div>
            <div class="room-tree"></div>
            <div class="room-path"></div>
            <div class="room-grass"></div>

            <!-- 池塘 -->
            <div class="room-pond"></div>

            <!-- 喷泉 -->
            <div class="room-fountain">
                <div class="fountain-base"></div>
                <div class="fountain-pillar"></div>
                <div class="fountain-bowl"></div>
                <div class="fountain-water"></div>
                <div class="fountain-jet"></div>
                <div class="fountain-splash"></div>
                <div class="fountain-splash"></div>
                <div class="fountain-splash"></div>
            </div>

            <!-- 星光收集物 -->
            <div class="room-collectible" id="garden-collectible-star" onclick="collectGardenStar(event)">
                <span class="room-collectible-star">✨</span>
                <span class="room-collectible-label">点击收集</span>
            </div>
        </div>

        <!-- 玩家头像 -->
        ${players.map((name, index) => {
            const spot = spots[index % spots.length];
            const isMe = name === currentUser;
            const label = isMe ? `${name}（你）` : name;
            return `
                <div class="room-avatar ${isMe ? "me" : ""}" style="left:${spot.left}%;top:${spot.top}%">
                    <span>${isMe ? getPlayerIcon().slice(0, 1) : "游"}</span>
                    <em>${escapeHtml(label)}</em>
                </div>
            `;
        }).join("")}

        <!-- 星光粒子容器 -->
        <div id="rsl-stars"></div>
    `;

    // 初始化星光粒子
    initSmallSceneStars();
}

// 初始化小型场景的星光粒子（用于等待房间小场景）
function initSmallSceneStars() {
    const container = document.getElementById("rsl-stars");
    if (!container) return;

    container.innerHTML = "";
    _starPool = [];

    const particleCount = window.matchMedia("(max-width: 520px)").matches ? 4 : 6;
    const starEmojis = ["✨", "✦", "⭐", "✧"];

    for (let i = 0; i < particleCount; i++) {
        const el = document.createElement("div");
        el.className = "rsl-star";
        el.textContent = starEmojis[Math.floor(Math.random() * starEmojis.length)];
        el.style.left = (5 + Math.random() * 90) + "%";
        el.style.top = (60 + Math.random() * 35) + "%";
        el.style.animationDuration = (6 + Math.random() * 5) + "s";
        el.style.animationDelay = -(Math.random() * 8) + "s";
        el.style.fontSize = (0.7 + Math.random() * 0.4) + "rem";
        container.appendChild(el);
        _starPool.push(el);
    }
}

function playWaitingMiniGame() {
    if (!currentRoom) {
        showToast("先加入一个房间再玩等待互动", "info");
        return false;
    }
    if (currentRoom.game_state && currentRoom.game_state !== "waiting") {
        showToast("游戏已经开始啦，先专心跑迷宫", "info");
        return false;
    }
    const now = Date.now();
    if (now < waitingMiniCooldownUntil) {
        updateWaitingMiniStatus();
        return false;
    }

    // 通过服务器验证收集星光（防止刷新刷取）
    socket.emit("collect_garden_star", { current_coins: Number(playerStats.coins || 0) });
    return true;
}

function handleGardenStarResult(data) {
    if (data.success) {
        gardenStarPending = false;
        const previousCoins = Number(playerStats.coins || 0);
        playerStats.coins = data.coins;
        saveStats();
        updateWalletUI();
        renderShop();
        renderInventory();
        waitingMiniCooldownUntil = Date.now() + 8000;
        burstStars();
        spawnCoinFlyEffect(data.reward);
        updateWaitingMiniStatus();
        showToast(`✨ 收集星光 +${data.reward} 金币`, "success");
        soundSystem.playAchievement();

        // 更新所有金币计数器
        const coinCount = data.coins;

        // 更新场景中的金币计数（展开房间）
        animateRoomCoinCounter(previousCoins, coinCount, data.reward);

        // 更新收缩状态的场景金币计数
        const smallSceneCoinCount = document.getElementById("scene-coin-count");
        if (smallSceneCoinCount) {
            smallSceneCoinCount.textContent = coinCount;
            smallSceneCoinCount.classList.remove("coin-count-pop");
            void smallSceneCoinCount.offsetWidth;
            smallSceneCoinCount.classList.add("coin-count-pop");
        }

        const btn = document.querySelector(".room-scene-actions .btn-secondary");
        if (btn) {
            btn.classList.remove("btn-star-burst");
            void btn.offsetWidth;
            btn.classList.add("btn-star-burst");
        }
    } else {
        gardenStarPending = false;
        showToast(data.reason || "暂时无法收集星光", "warning");
        updateWaitingMiniStatus();
    }
}

function spawnCoinFlyEffect(reward = 1) {
    const firstVisible = selectors => selectors
        .flatMap(selector => [...document.querySelectorAll(selector)])
        .find(element => {
            const rect = element.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
        });
    const scene = firstVisible(["#room-scene-large", "#waiting-room-scene"]);
    const collectible = firstVisible(["#garden-collectible-star", ".room-collectible", ".garden-collectible-star"]);
    const wallet = firstVisible(["#room-scene-coin-counter", ".room-coin-counter", "#wallet-badge"]);
    if (!scene || !wallet) return;

    const sr = scene.getBoundingClientRect();
    const starRect = collectible?.getBoundingClientRect();
    const wr = wallet.getBoundingClientRect();

    // 起始位置：星星位置
    const cx = starRect?.width ? starRect.left + starRect.width / 2 : sr.left + sr.width * 0.5;
    const cy = starRect?.height ? starRect.top + starRect.height / 2 : sr.top + sr.height * 0.45;

    // 目标位置：顶部金币栏
    const tx = wr.left + wr.width / 2;
    const ty = wr.top + wr.height / 2;

    // 创建多个金币飞行动画
    const coinCount = Math.min(reward, 5); // 最多5个金币动画
    for (let i = 0; i < coinCount; i++) {
        setTimeout(() => {
            const coin = document.createElement("div");
            coin.className = "coin-fly";
            coin.style.left = cx + "px";
            coin.style.top = cy + "px";
            coin.style.setProperty("--fx", (tx - cx) + "px");
            coin.style.setProperty("--fy", (ty - cy) + "px");
            coin.style.setProperty("--coin-scale", (0.82 + Math.random() * 0.34).toFixed(2));
            document.body.appendChild(coin);
            setTimeout(() => coin.remove(), 800);
        }, i * 80);
    }
    wallet.classList.remove("is-receiving");
    void wallet.offsetWidth;
    wallet.classList.add("is-receiving");
    setTimeout(() => wallet.classList.remove("is-receiving"), 950);
}

function animateRoomCoinCounter(fromValue, toValue, reward) {
    const countEl = document.getElementById("room-scene-coin-count");
    const gainEl = document.getElementById("room-scene-coin-gain");
    const counter = document.getElementById("room-scene-coin-counter");
    if (!countEl) return;
    countEl.textContent = fromValue;
    if (gainEl) gainEl.textContent = `+${reward}`;
    counter?.classList.remove("is-receiving");
    void counter?.offsetWidth;
    counter?.classList.add("is-receiving");
    setTimeout(() => {
        countEl.textContent = toValue;
        countEl.classList.remove("coin-count-pop");
        void countEl.offsetWidth;
        countEl.classList.add("coin-count-pop");
    }, 520);
    setTimeout(() => {
        counter?.classList.remove("is-receiving");
        if (gainEl) gainEl.textContent = "";
    }, 1050);
}

function updateRoomDetail() {
    document.getElementById("rd-name").textContent = currentRoom.name;
    document.getElementById("rd-status").textContent = currentRoom.status;
    document.getElementById("rd-host").textContent = currentRoom.host;
    document.getElementById("rd-created").textContent = currentRoom.created;
    document.getElementById("rd-config").textContent =
        `${currentRoom.config.rows}×${currentRoom.config.cols} · ${currentRoom.config.algorithm} · ${currentRoom.config.mode}`;
    updateWaitingMiniStatus();
    renderWaitingRoomScene();

    const playersEl = document.getElementById("rd-players");
    playersEl.innerHTML = currentRoom.players.map(p => `
        <li class="${p === currentUser ? 'current' : ''}">
            ${p === currentUser ? '🟢 ' : ''}${p}
            ${p === currentRoom.host ? ' 👑' : ''}
        </li>
    `).join("");

    const scoresEl = document.getElementById("rd-scores");
    const scores = currentRoom.scores || [];
    scoresEl.innerHTML = scores.length > 0
        ? scores.map((s, i) => `<tr><td>${i + 1}</td><td>${s.username}</td><td>${s.time_sec.toFixed(2)}</td><td>${s.steps}</td></tr>`).join("")
        : "<tr><td colspan='4'>暂无成绩</td></tr>";

    const hostControls = document.getElementById("host-controls");
    hostControls.style.display = (isHost && currentRoom.status === "等待中") ? "block" : "none";
}

function startGame() {
    if (!isHost) {
        showToast("只有房主可以开始游戏", "error");
        return;
    }
    socket.emit("start_game", {});
}

function syncSelectedCharacterFromServer(playerCharacters) {
    if (!playerCharacters) return;
    gameState.playerCharacters = playerCharacters;
    const mine = currentUser ? playerCharacters[currentUser] : null;
    if (mine) {
        gameState.selectedCharacter = _resolvePlayableCharacterId(mine);
        playerStats.activeCharacter = gameState.selectedCharacter;
        saveStats();
    }
}

function handleGameStart(data) {
    try {
        showGamePanel();
        // 更新玩家皮肤数据
        if (data.player_skins) {
            gameState.playerSkins = data.player_skins;
        }
        if (data.player_characters) {
            syncSelectedCharacterFromServer(data.player_characters);
        }
        initGame(data);
        // 初始化机关视觉系统
        initMechanismsFromMaze();
        startMechanismAnimLoop();
        // 预加载当前选中角色的精灵
        loadCharacterSprite(gameState.selectedCharacter);
        startGameLoop();
        soundSystem.playJoin();
    } catch (e) {
        console.error("游戏初始化错误:", e);
        showToast("游戏启动失败：" + e.message, "error");
        document.getElementById("game-panel").style.display = "none";
        document.getElementById("lobby-panel").style.display = "block";
    }
}

function handleGameState(data) {
    showGamePanel();
    gameState.isPlaying = true;
    gameState.maze = data.maze;
    gameState.players = data.player_positions || data.player_pos || {};
    gameState.playerPos = gameState.players[currentUser] || [...(data.maze.start || [0, 0])];
    gameState.playerScores = data.player_scores || {};
    gameState.gameEndRewardKey = null;
    gameState.pendingMoveTarget = null;
    gameState.pendingMoveUntil = 0;
    gameState.pendingBlink = false;
    // 更新联机皮肤同步数据
    if (data.player_skins) {
        gameState.playerSkins = data.player_skins;
    }
    if (data.player_characters) {
        syncSelectedCharacterFromServer(data.player_characters);
    }
    gameState.obstacles = data.obstacles || [];
    gameState.timerWalls = data.timer_walls || [];
    gameState.timerWallsVisible = data.timer_walls_visible !== false;
    gameState.items = data.items || [];
    gameState.config = data.config || null;
    gameState.mode = (data.config && data.config.mode) || gameState.mode || "普通模式";
    gameState.timeLimit = (data.config && data.config.time_limit) || null;
    gameState.isSolo = (data.config && data.config.solo) || false;
    gameState.activePlayers = Object.keys(gameState.players);
    gameState.lastDirection = { dr: 0, dc: 1 };
    initEquipmentForRun();
    initMechanismsFromMaze();
    startMechanismAnimLoop();
    loadCharacterSprite(gameState.selectedCharacter);
    resizeCanvas();
    updateGameUI();
    startGameLoop();
    render();
}

function handlePlayerSkinUpdate(data) {
    // 处理其他玩家皮肤更新
    if (data.username && data.skin) {
        gameState.playerSkins[data.username] = data.skin;
        if (gameState.isPlaying) {
            render();
        }
        showToast(`「${data.username}」更换了皮肤`, "info");
    }
}

function handleGameUpdate(data) {
    if (gameState.resetPending && data.reset_player !== currentUser) {
        return;
    }
    if (data.reset_player === currentUser) {
        gameState.resetPending = false;
    }

    const nextPlayerPositions = data.player_positions || data.player_pos;
    if (nextPlayerPositions) {
        updateTrackedPlayerMovement(gameState.players || {}, nextPlayerPositions);
    }
    if (data.player_positions) {
        gameState.players = data.player_positions;
    } else if (data.player_pos) {
        gameState.players = data.player_pos;
    }
    if (data.maze) {
        gameState.maze = data.maze;
    }
    if (gameState.players && gameState.players[currentUser]) {
        const serverPos = gameState.players[currentUser];
        if (gameState.isSolo && data.hit_obstacle !== currentUser && data.reset_player !== currentUser && !(Array.isArray(data.hit_players) && data.hit_players.includes(currentUser))) {
            gameState.players[currentUser] = [...gameState.playerPos];
            gameState.activePlayers = Object.keys(gameState.players || {});
            gameState.playerScores = data.player_scores;
            if (gameState.playerScores && gameState.playerScores[currentUser]) {
                gameState.playerScores[currentUser].steps = gameState.steps;
            }
            if (data.obstacles) gameState.obstacles = data.obstacles;
            if (data.items) gameState.items = data.items;
            if (data.timer_walls) gameState.timerWalls = data.timer_walls;
            if (typeof data.timer_walls_visible === "boolean") gameState.timerWallsVisible = data.timer_walls_visible;
            render();
            return;
        }
        const waitingForMoveAck = Date.now() < (gameState.pendingMoveUntil || 0);
        const pendingTarget = gameState.pendingMoveTarget;
        const serverConfirmedPending = pendingTarget && serverPos[0] === pendingTarget[0] && serverPos[1] === pendingTarget[1];
        const serverDiffers = gameState.playerPos && (serverPos[0] !== gameState.playerPos[0] || serverPos[1] !== gameState.playerPos[1]);
        if (serverConfirmedPending) {
            gameState.pendingMoveTarget = null;
            gameState.pendingMoveUntil = 0;
            gameState.pendingBlink = false;
            gameState.playerPos = [...serverPos];
        } else if (waitingForMoveAck && serverDiffers && data.hit_obstacle !== currentUser && data.reset_player !== currentUser) {
            gameState.players[currentUser] = [...gameState.playerPos];
        } else {
            gameState.playerPos = [...serverPos];
        }
    }
    gameState.activePlayers = Object.keys(gameState.players || {});

    gameState.playerScores = data.player_scores;
    if (gameState.playerScores && gameState.playerScores[currentUser]) {
        gameState.steps = gameState.playerScores[currentUser].steps || 0;
    }

    if (data.obstacles) {
        gameState.obstacles = data.obstacles;
    }
    if (data.items) {
        gameState.items = data.items;
    }
    if (data.timer_walls) {
        gameState.timerWalls = data.timer_walls;
    }
    if (typeof data.timer_walls_visible === "boolean") {
        gameState.timerWallsVisible = data.timer_walls_visible;
    }
    if (data.player_characters) {
        syncSelectedCharacterFromServer(data.player_characters);
    }

    if (data.hit_obstacle && data.hit_obstacle === currentUser) {
        soundSystem.playHitWall();
        showToast("撞到障碍物了！回到起点", "error");
    }
    if (Array.isArray(data.hit_players) && data.hit_players.includes(currentUser)) {
        soundSystem.playHitWall();
        showToast("移动障碍物撞到了你，已回到起点", "error");
    }

    render();
}

function handleGameEnd(data) {
    gameState.isPlaying = false;
    cancelAnimationFrame(animationFrame);
    stopMechanismAnimLoop();
    // 更新 Goal Gate 到胜利状态
    if (_mechanismRender.goalGate) {
        _mechanismRender.goalGate.state = MECHANISM_STATE.GOAL.VICTORY;
        render();
    }
    if (data.player_positions) {
        gameState.players = data.player_positions;
        if (data.player_positions[currentUser]) {
            gameState.playerPos = [...data.player_positions[currentUser]];
        }
        render();
    }
    gameState.pendingMoveTarget = null;
    gameState.pendingMoveUntil = 0;
    gameState.pendingBlink = false;
    if (data.player_scores) {
        gameState.playerScores = data.player_scores;
    }
    if (data.items) {
        gameState.items = data.items;
    }
    showGameOver(data);
}

function handleTimerWallsState(data) {
    gameState.timerWallsVisible = data.visible;
    render();
}

function handleMazeEditLocked(data) {
    isEditLocked = data.locked;
    mazeEditLock = data.username;

    if (data.username === currentUser) {
        gameState.editMode = data.locked;
        showToast(data.message, "info");
    } else if (data.locked) {
        gameState.editMode = false;
        showToast("Player " + data.username + " is editing maze", "warning");
    } else {
        showToast(data.message, "info");
    }

    updateEditModeUI();
}

function handleMazeEditApplied(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    console.log("[MAZE_EDIT] Wall broken (" + data.r1 + "," + data.c1 + ")-(" + data.r2 + "," + data.c2 + "), version: " + data.version);
    render();
}

function handleMazeEditConflict(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    showToast(data.message, "error");
    showToast("Refreshing maze data...", "warning");
    render();
}

function handleMazeSyncResponse(data) {
    gameState.maze = data.maze;
    gameState.editVersion = data.version;
    console.log("[MAZE_SYNC] Maze synced, version: " + data.version);

    if (data.edit_lock === currentUser) {
        gameState.editMode = true;
        isEditLocked = true;
        mazeEditLock = currentUser;
    }

    render();
}

function requestEditLock() {
    socket.emit("maze_edit_lock", {});
    showToast("Requesting edit lock...", "info");
}

function releaseEditLock() {
    socket.emit("maze_edit_unlock", {});
    gameState.editMode = false;
    isEditLocked = false;
    updateEditModeUI();
}

function submitMazeEdit(r1, c1, r2, c2) {
    socket.emit("maze_edit", {
        r1: r1, c1: c1, r2: r2, c2: c2,
        version: gameState.editVersion
    });
}

function syncMaze() {
    socket.emit("maze_sync", {});
    showToast("Syncing maze data...", "info");
}

function updateEditModeUI() {
    const editBtn = document.getElementById("edit-maze-btn");
    const editControls = document.getElementById("maze-edit-controls");
    if (editBtn) {
        if (isEditLocked && mazeEditLock === currentUser) {
            editBtn.textContent = "Release Edit Lock";
            editBtn.classList.remove("btn-secondary");
            editBtn.classList.add("btn-danger");
        } else if (isEditLocked) {
            editBtn.textContent = "Held by " + mazeEditLock;
            editBtn.disabled = true;
        } else {
            editBtn.textContent = "Get Edit Lock";
            editBtn.disabled = false;
            editBtn.classList.remove("btn-danger");
            editBtn.classList.add("btn-secondary");
        }
    }
    if (editControls) {
        editControls.style.display = (gameState.editMode || isEditLocked) ? "block" : "none";
    }
}

function handleMazeCellClick(r, c) {
    if (!gameState.editMode || !gameState.maze) return;

    if (gameState.selectedCell === null) {
        gameState.selectedCell = {r: r, c: c};
        showToast("Cell (" + r + ", " + c + ") selected, choose adjacent cell", "info");
    } else {
        const first = gameState.selectedCell;
        gameState.selectedCell = null;

        const dr = Math.abs(first.r - r);
        const dc = Math.abs(first.c - c);

        if ((dr === 1 && dc === 0) || (dr === 0 && dc === 1)) {
            submitMazeEdit(first.r, first.c, r, c);
        } else {
            showToast("Please select adjacent cell", "error");
        }
    }
}

function initGame(data) {
    gameState.isPlaying = true;
    gameState.isPaused = false;
    gameState.maze = data.maze;

    // 兼容旧服务端（无 player_positions 字段）：从 players 数组推算初始位置
    let positions = data.player_positions || data.player_pos;
    if (!positions || Object.keys(positions).length === 0) {
        positions = {};
        const start = data.maze.start || [0, 0];
        (data.players || [currentUser]).forEach(p => { positions[p] = [...start]; });
    }
    gameState.players      = positions;
    gameState.playerPos    = positions[currentUser] || [...(data.maze.start || [0, 0])];
    gameState.activePlayers = Object.keys(positions);
    gameState.playerScores = data.player_scores || {};
    gameState.gameEndRewardKey = null;
    gameState.pendingMoveTarget = null;
    gameState.pendingMoveUntil = 0;
    gameState.pendingBlink = false;

    gameState.steps         = 0;
    gameState.startTime     = Date.now();
    gameState.pauseStartedAt = null;
    gameState.elapsedTime   = 0;
    gameState.mode          = (data.config && data.config.mode) || "普通模式";
    gameState.config        = data.config || null;
    gameState.timeLimit     = (data.config && data.config.time_limit) || null;
    gameState.obstacles     = data.obstacles   || [];
    gameState.timerWalls    = data.timer_walls || [];
    gameState.currentTheme  = settings.currentTheme || 0;
    gameState.viewRange     = Math.max(settings.viewRange || 3, isEquipped("flashlight") ? 4 : 3);
    gameState.editMode      = false;
    gameState.editVersion   = 0;
    gameState.selectedCell  = null;
    gameState.items         = data.items || [];
    gameState.compassActive = false;
    gameState.shieldActive  = false;
    gameState.isSolo        = (data.config && data.config.solo) || false;
    gameState.lastDirection = { dr: 0, dc: 1 };
    initEquipmentForRun();

    if (gameState.compassTimer) {
        clearTimeout(gameState.compassTimer);
        gameState.compassTimer = null;
    }

    resizeCanvas();
    updateGameUI();
}

function showGamePanel() {
    const lobbyPanel = document.getElementById("lobby-panel");
    const roomView = document.getElementById("room-view");
    const gamePanel = document.getElementById("game-panel");
    if (lobbyPanel) lobbyPanel.style.display = "none";
    if (roomView) roomView.style.display = "none";
    if (gamePanel) gamePanel.style.display = "block";
    applyGameLayoutState();
    resizeCanvas();
}

function handleViewportResize() {
    if (gameState.maze && gameState.isPlaying) {
        resizeCanvas();
        render();
    }
}

function applyGameLayoutState() {
    const container = document.querySelector(".game-container");
    const toggle = document.getElementById("game-sidebar-toggle");
    const scaleBtn = document.getElementById("game-scale-btn");
    if (container) {
        container.classList.toggle("game-sidebar-collapsed", gameSidebarCollapsed);
    }
    if (toggle) {
        toggle.textContent = gameSidebarCollapsed ? "显示侧栏" : "隐藏侧栏";
        toggle.title = gameSidebarCollapsed ? "显示游戏侧边栏" : "隐藏游戏侧边栏";
    }
    if (scaleBtn) {
        scaleBtn.textContent = `画面：${Math.round(gameScaleFactor * 100)}%`;
    }
}

function toggleGameSidebar() {
    gameSidebarCollapsed = !gameSidebarCollapsed;
    localStorage.setItem("mazeGameSidebarCollapsed", gameSidebarCollapsed ? "1" : "0");
    applyGameLayoutState();
    requestAnimationFrame(() => {
        resizeCanvas();
        render();
    });
}

function setGameScaleFactor(value) {
    gameScaleFactor = Math.max(0.35, Math.min(2.5, Number(value) || 1));
    localStorage.setItem("mazeGameScaleFactor", String(gameScaleFactor));
    applyGameLayoutState();
    resizeCanvas();
    render();
}

function adjustGameScale(delta) {
    setGameScaleFactor(gameScaleFactor + delta);
}

function resetGameScale() {
    setGameScaleFactor(1);
}

function applyLobbyLayoutState() {
    const grid = document.querySelector(".lobby-grid");
    const toggle = document.getElementById("lobby-sidebar-toggle");
    const togglePanel = document.getElementById("lobby-sidebar-toggle-panel");
    if (grid) {
        grid.classList.toggle("lobby-sidebar-collapsed", lobbySidebarCollapsed);
    }
    if (toggle) {
        toggle.textContent = lobbySidebarCollapsed ? "显示侧栏" : "隐藏侧栏";
        toggle.title = lobbySidebarCollapsed ? "显示房间与聊天侧栏" : "隐藏房间与聊天侧栏";
    }
    if (togglePanel) {
        togglePanel.textContent = lobbySidebarCollapsed ? "显示侧栏" : "隐藏侧栏";
        togglePanel.title = lobbySidebarCollapsed
            ? "显示房间与聊天侧栏"
            : "隐藏房间与聊天侧栏";
    }
}

function toggleLobbySidebar() {
    lobbySidebarCollapsed = !lobbySidebarCollapsed;
    localStorage.setItem("mazeLobbySidebarCollapsed", lobbySidebarCollapsed ? "1" : "0");
    applyLobbyLayoutState();
}

function openCurrentRoomView() {
    if (!currentRoom) {
        if (lobbySidebarCollapsed) {
            lobbySidebarCollapsed = false;
            localStorage.setItem("mazeLobbySidebarCollapsed", "0");
            applyLobbyLayoutState();
        }
        showToast("请先加入或创建一个房间", "info");
        return;
    }
    showRoomView(currentRoom);
}

function applyRoomLayoutState() {
    const roomView = document.getElementById("room-view");
    const sidebarToggle = document.getElementById("room-sidebar-toggle");
    const expandToggle = document.getElementById("room-expand-toggle");
    if (roomView) {
        roomView.classList.toggle("room-sidebar-collapsed", roomSidebarCollapsed);
        roomView.classList.toggle("room-expanded", roomExpanded);
    }
    if (sidebarToggle) {
        sidebarToggle.textContent = roomSidebarCollapsed ? "显示侧栏" : "隐藏侧栏";
    }
    if (expandToggle) {
        expandToggle.textContent = roomExpanded ? "恢复管理视图" : "沉浸展开";
    }
}

function toggleRoomSidebar() {
    roomSidebarCollapsed = !roomSidebarCollapsed;
    localStorage.setItem("mazeRoomSidebarCollapsed", roomSidebarCollapsed ? "1" : "0");
    applyRoomLayoutState();
}

function toggleRoomExpanded() {
    roomExpanded = !roomExpanded;
    if (roomExpanded) roomSidebarCollapsed = true;
    else roomSidebarCollapsed = false;
    localStorage.setItem("mazeRoomExpanded", roomExpanded ? "1" : "0");
    localStorage.setItem("mazeRoomSidebarCollapsed", roomSidebarCollapsed ? "1" : "0");
    applyRoomLayoutState();
}

function exitGame() {
    if (confirm("确定要退出游戏吗？")) {
        gameState.isPlaying = false;
        cancelAnimationFrame(animationFrame);
        // 用 leave_room_req 让服务器正确清理房间
        if (currentRoom) {
            socket.emit("leave_room_req", {});
        }
        _returnToLobby();
    }
}

function _returnToLobby() {
    currentRoom = null;
    isHost = false;
    const roomView = document.getElementById("room-view");
    if (roomView) roomView.style.display = "none";
    document.getElementById("game-panel").style.display = "none";
    document.getElementById("lobby-panel").style.display = "block";
    document.getElementById("no-room").style.display = "block";
    document.getElementById("room-detail").style.display = "none";
    document.getElementById("game-over-modal").style.display = "none";
    showToast("已返回大厅");
}

function handleCanvasClick(e) {
    if (!gameState.maze) return;

    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    const cellSize = Math.min(canvas.width / (2 * gameState.maze.cols + 1),
                             canvas.height / (2 * gameState.maze.rows + 1));

    const gc = Math.floor(x / cellSize);
    const gr = Math.floor(y / cellSize);

    const r = Math.floor(gr / 2);
    const c = Math.floor(gc / 2);

    if (r >= 0 && r < gameState.maze.rows && c >= 0 && c < gameState.maze.cols) {
        if (gameState.editMode) {
            handleMazeCellClick(r, c);
        }
    }
}

function resizeCanvas() {
    if (!gameState.maze || !gameState.maze.grid || !canvas) return;
    const grid = gameState.maze.grid;
    const wrapper = document.querySelector(".game-canvas-wrapper");
    const wrapperStyle = wrapper ? getComputedStyle(wrapper) : null;
    const padX = wrapperStyle ? parseFloat(wrapperStyle.paddingLeft) + parseFloat(wrapperStyle.paddingRight) : 24;
    const padY = wrapperStyle ? parseFloat(wrapperStyle.paddingTop) + parseFloat(wrapperStyle.paddingBottom) : 24;
    const availableWidth = Math.max(220, (wrapper ? wrapper.clientWidth : window.innerWidth) - padX);
    const availableHeight = Math.max(220, (wrapper ? wrapper.clientHeight : window.innerHeight - 50) - padY);
    const fitSize = Math.min(availableWidth / grid[0].length, availableHeight / grid.length);
    cellSize = Math.max(2, fitSize * gameScaleFactor);

    canvas.width  = Math.max(1, Math.round(grid[0].length * cellSize));
    canvas.height = Math.max(1, Math.round(grid.length * cellSize));
    if (wrapper) {
        wrapper.classList.toggle("maze-overflowing", canvas.width > availableWidth || canvas.height > availableHeight);
    }
}

function startGameLoop() {
    cancelAnimationFrame(animationFrame);
    function loop() {
        if (!gameState.isPlaying) return;

        if (!gameState.isPaused) {
            updateGame();
        }
        render();
        animationFrame = requestAnimationFrame(loop);
    }
    loop();
}

function updateGame() {
    gameState.elapsedTime = (Date.now() - gameState.startTime) / 1000;
    updateGameUI();

    if (gameState.timeLimit && gameState.elapsedTime >= gameState.timeLimit) {
        gameOver(false);
    }
}

function updateGameUI() {
    const titleEl = document.getElementById("game-title");
    const modeEl = document.getElementById("game-mode");
    const timeEl = document.getElementById("game-time");
    const stepsEl = document.getElementById("game-steps");

    if (titleEl && gameState.maze) {
        titleEl.textContent = `迷宫游戏 · ${gameState.maze.rows}×${gameState.maze.cols} 格`;
    }
    modeEl.textContent = `模式：${gameState.mode}`;

    if (gameState.timeLimit) {
        const remaining = Math.max(0, gameState.timeLimit - gameState.elapsedTime);
        timeEl.textContent = `⏱️ ${formatTime(remaining)} / ${formatTime(gameState.timeLimit)}`;
        timeEl.style.color = remaining < 30 ? "#f85149" : "#e6edf3";
    } else {
        timeEl.textContent = `⏱️ ${formatTime(gameState.elapsedTime)}`;
        timeEl.style.color = "#e6edf3";
    }

    stepsEl.textContent = `👣 ${gameState.steps} 步`;

    renderPlayerStates();
    renderGameScores();
    renderBuffStatus();
}

function initEquipmentForRun() {
    gameState.equipment = {
        hammer: { uses: isEquipped("hammer") ? 3 : 0 },
        power_arm: { uses: isEquipped("power_arm") ? 2 : 0, carryingWall: false },
        sprint_shoes: { uses: isEquipped("sprint_shoes") ? 3 : 0 },
    };
}

// 装备功能说明数据
const EQUIP_INFO = {
    sprint: {
        title: "👟 闪烁冲刺靴",
        items: [
            { icon: "⚡", text: "闪烁突进：E键瞬移3格" },
            { icon: "🧱", text: "可穿墙：穿边界从另一边出" },
            { icon: "🛡️", text: "无敌护盾：闪烁时免疫碰撞" },
            { icon: "⚡", text: "加速冲刺：闪烁后3秒速度翻倍" },
            { icon: "⏱️", text: "冷却时间：5秒" },
            { icon: "🔢", text: "使用次数：3次/局" },
        ]
    },
    hammer: {
        title: "🔨 破墙锤",
        items: [
            { icon: "🔨", text: "H键破墙：破坏前方墙壁或障碍物" },
            { icon: "🧱", text: "可破坏普通墙块开辟新路" },
            { icon: "❌", text: "无法破坏边界墙" },
            { icon: "🔢", text: "使用次数：3次/局" },
        ]
    },
    power: {
        title: "🦾 巨力臂",
        items: [
            { icon: "🦾", text: "长按 G：弹出方向选择轮盘" },
            { icon: "⬆️", text: "点击方向：拾取/放置对应方向的墙块" },
            { icon: "🔄", text: "拾取后需再次长按G放置" },
            { icon: "🧱", text: "可搬动墙块改变迷宫地形" },
            { icon: "🔢", text: "使用次数：2次/局" },
        ]
    }
};

function toggleEquipInfo(equipId) {
    const panel = document.getElementById("equip-info-panel");
    const content = document.getElementById("equip-info-content");
    const title = document.getElementById("equip-info-title");

    if (!panel || !content) return;

    // 如果点击同一个按钮，关闭面板
    if (panel.style.display !== "none" && panel.dataset.currentEquip === equipId) {
        panel.style.display = "none";
        panel.dataset.currentEquip = "";
        return;
    }

    // 如果没有指定装备，关闭面板
    if (!equipId || !EQUIP_INFO[equipId]) {
        panel.style.display = "none";
        panel.dataset.currentEquip = "";
        return;
    }

    const info = EQUIP_INFO[equipId];
    title.textContent = info.title;
    content.innerHTML = info.items.map(item => `
        <div class="equip-info-item">
            <span class="ei-icon">${item.icon}</span>
            <span class="ei-text">${item.text}</span>
        </div>
    `).join("");

    panel.style.display = "block";
    panel.dataset.currentEquip = equipId;
}

function renderBuffStatus() {
    const el = document.getElementById("player-buff-status");
    if (!el) return;
    const buffs = [];
    if (gameState.compassActive) buffs.push("🧭 指南针激活中");
    if (gameState.shieldActive)  buffs.push("🛡️ 护盾就绪");
    if (isEquipped("flashlight")) buffs.push("🔦 手电筒已装备");
    if (isEquipped("sprint_shoes")) {
        const sprint = gameState.equipment?.sprint_shoes || {};
        const uses = sprint.uses ?? 0;
        const cooldown = gameState.sprintCooldown && Date.now() < gameState.sprintCooldown;
        const boosting = gameState.sprintBoost;
        const invincible = gameState.sprintInvincible;

        let status = `👟 闪烁靴: ${uses}次`;
        if (cooldown) {
            const remaining = Math.ceil((gameState.sprintCooldown - Date.now()) / 1000);
            status += ` [冷却${remaining}s]`;
        } else if (boosting) {
            status += " [⚡加速中]";
        } else if (invincible) {
            status += " [🛡️无敌]";
        }
        buffs.push(status);
    }
    if (isEquipped("hammer")) buffs.push(`🔨 破墙锤 ${gameState.equipment?.hammer?.uses ?? 0} 次`);
    if (isEquipped("power_arm")) {
        const power = gameState.equipment?.power_arm || {};
        let status = `🦾 巨力臂 ${power.uses ?? 0}次`;
        if (power.carryingWall) {
            status = `🦾 搬运墙块中 (长按G放置)`;
        }
        buffs.push(status);
    }
    el.innerHTML = buffs.length
        ? buffs.map(b => `<div class="buff-tag">${b}</div>`).join("")
        : `<div style="color:#484f58;font-size:.76rem;">无特殊状态</div>`;
}

function renderPlayerStates() {
    const container = document.getElementById("player-states");
    const players = Object.entries(gameState.players || {});

    container.innerHTML = players.map(([name, pos]) => {
        const isMe = name === currentUser;
        const score = gameState.playerScores[name] || {};
        const finished = score.finished;
        return `
            <div class="player-state ${isMe ? 'me' : ''} ${finished ? 'finished' : ''}">
                <span class="player-name">${name}${isMe ? ' (你)' : ''}</span>
                <span class="player-status">${finished ? '✅ 已通关' : '🏃 进行中'}</span>
            </div>
        `;
    }).join("");
}

function renderGameScores() {
    const tbody = document.getElementById("game-scores");
    const scores = Object.entries(gameState.playerScores || {})
        .filter(([, s]) => s.finished)
        .sort((a, b) => a[1].time_sec - b[1].time_sec);

    if (scores.length === 0) {
        tbody.innerHTML = "<tr><td colspan='4'>暂无成绩</td></tr>";
        return;
    }

    tbody.innerHTML = scores.map(([name, s], i) => `
        <tr class="${name === currentUser ? 'current-user' : ''}">
            <td>${i + 1}</td>
            <td>${name}</td>
            <td>${s.time_sec.toFixed(2)}s</td>
            <td>${s.steps}</td>
        </tr>
    `).join("");
}

function render() {
    if (!gameState.maze || !gameState.maze.grid) return;

    // 选择主题：检查是否启用自定义主题
    let theme;
    if (settings.useCustomTheme && settings.customTheme) {
        theme = settings.customTheme;
    } else {
        theme = THEMES[gameState.currentTheme] || THEMES[0];
    }

    const grid = gameState.maze.grid;
    const maze = gameState.maze;

    ctx.fillStyle = theme.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    for (let gr = 0; gr < grid.length; gr++) {
        for (let gc = 0; gc < grid[0].length; gc++) {
            const x = gc * cellSize;
            const y = gr * cellSize;

            let isVisible = true;
            if (gameState.mode && gameState.mode.includes("黑暗") && gameState.playerPos && !gameState.compassActive) {
                const playerGr = 2 * gameState.playerPos[0] + 1;
                const playerGc = 2 * gameState.playerPos[1] + 1;
                const dist = Math.sqrt(((gr - playerGr) / 2) ** 2 + ((gc - playerGc) / 2) ** 2);
                isVisible = dist <= gameState.viewRange;
            }

            if (!isVisible) {
                ctx.fillStyle = theme.fog;
            } else if (grid[gr][gc] === 1) {
                ctx.fillStyle = theme.wall;
            } else {
                ctx.fillStyle = theme.path;
            }

            ctx.fillRect(x, y, cellSize, cellSize);

            if (isVisible) {
                if (grid[gr][gc] === 1) {
                    drawRoomTileTexture("stone", x, y, cellSize, 0.46);
                } else {
                    const pathTexture = gameState.currentTheme === 2 ? "grass" : "soil";
                    drawRoomTileTexture(pathTexture, x, y, cellSize, 0.20);
                }
            }

            if (isVisible) {
                ctx.strokeStyle = "rgba(15, 23, 18, 0.18)";
                ctx.lineWidth = Math.max(0.35, cellSize * 0.025);
                ctx.strokeRect(x, y, cellSize, cellSize);
            }
        }
    }

    // 绘制起点标识
    const startRow = maze.start[0], startCol = maze.start[1];
    const isDark = gameState.mode && gameState.mode.includes("黑暗");
    const compassReveal = gameState.compassActive;  // 指南针激活时忽略黑暗遮挡

    if (!isDark || compassReveal || isCellVisible(startRow, startCol)) {
        drawStartMarker(startRow, startCol, false);
    }

    // 绘制终点标识
    if (!isDark || compassReveal || isCellVisible(maze.end[0], maze.end[1])) {
        const endX = (2 * maze.end[1] + 1) * cellSize;
        const endY = (2 * maze.end[0] + 1) * cellSize;
        ctx.fillStyle = theme.end;
        ctx.beginPath();
        ctx.arc(endX + cellSize / 2, endY + cellSize / 2, cellSize * 0.4, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = "#fff";
        ctx.font = `${cellSize * 0.5}px Arial`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("🏁", endX + cellSize / 2, endY + cellSize / 2);
    }

    // 绘制道具（隐藏收集道具）
    (gameState.items || []).forEach(item => {
        if (item.collected) return;
        const [ir, ic] = item.pos;
        if (!isDark || compassReveal || isCellVisible(ir, ic)) {
            const ix = (2 * ic + 1) * cellSize;
            const iy = (2 * ir + 1) * cellSize;
            // 道具光晕
            ctx.fillStyle = "rgba(255, 215, 0, 0.2)";
            ctx.beginPath();
            ctx.arc(ix + cellSize / 2, iy + cellSize / 2, cellSize * 0.45, 0, Math.PI * 2);
            ctx.fill();
            // 道具图标
            ctx.font = `${Math.max(10, cellSize * 0.45)}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(item.icon || "⭐", ix + cellSize / 2, iy + cellSize / 2);
        }
    });

    gameState.obstacles.forEach(obs => {
        if (!gameState.mode.includes("黑暗") || isCellVisible(obs[0], obs[1])) {
            const ox = (2 * obs[1] + 1) * cellSize;
            const oy = (2 * obs[0] + 1) * cellSize;
            ctx.fillStyle = "#f85149";
            ctx.beginPath();
            ctx.arc(ox + cellSize / 2, oy + cellSize / 2, cellSize * 0.35, 0, Math.PI * 2);
            ctx.fill();

            // 添加障碍物图标
            ctx.fillStyle = "#fff";
            ctx.font = `${cellSize * 0.4}px Arial`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("🚧", ox + cellSize / 2, oy + cellSize / 2);
        }
    });

    // 渲染计时墙（动态变化的墙）
    if (gameState.timerWallsVisible) {
        gameState.timerWalls.forEach(wall => {
            wall.forEach(([r, c]) => {
                if (!gameState.mode.includes("黑暗") || isCellVisible(r, c)) {
                    const gr = 2 * r + 1;
                    const gc = 2 * c + 1;
                    const x = gc * cellSize;
                    const y = gr * cellSize;

                    // 计时墙用闪烁的橙色表示
                    ctx.fillStyle = "#f59e0b";
                    ctx.fillRect(x, y, cellSize, cellSize);
                    ctx.strokeStyle = "#d97706";
                    ctx.lineWidth = 2;
                    ctx.strokeRect(x, y, cellSize, cellSize);
                }
            });
        });
    }

    // ── 绘制核心机关（Patrol Gate / Goal Gate）─────────────────
    tickCharacterAnimations();
    updateMechanismStates();
    _mechanismRender.timerWalls.forEach(tw => drawMechanismTimerWall(tw));
    _mechanismRender.patrolGates.forEach(gate => drawMechanismPatrolGate(gate));
    drawMechanismGoalGate(_mechanismRender.goalGate);

    const displayedPlayers = { ...(gameState.players || {}) };
    if (currentUser && gameState.playerPos) {
        displayedPlayers[currentUser] = [...gameState.playerPos];
    }

    Object.entries(displayedPlayers).forEach(([name, pos]) => {
        if (!pos) return;

        const isMe = name === currentUser;
        const px = (2 * pos[1] + 1) * cellSize;
        const py = (2 * pos[0] + 1) * cellSize;

        if (isMe || !gameState.mode.includes("黑暗") || isCellVisible(pos[0], pos[1])) {
            // 联机皮肤同步：优先使用服务端下发的皮肤，其他玩家显示对应皮肤
            // 兼容旧皮肤 ID：通过 _resolveCharId 映射到角色 ID
            const skinId = isMe
                ? (playerStats.activeSkin || "default")
                : (gameState.playerSkins[name] || "default");
            const syncedCharacter = gameState.playerCharacters[name];
            const charId = _resolveCharId(
                syncedCharacter || (isMe ? gameState.selectedCharacter : _skinToCharacter(skinId))
            );

            // 判断是否在移动
            const lastMove = _playerLastMoveTime[name] || 0;
            const isMoving = (Date.now() - lastMove) < 400;

            // 计算方向
            let dir = "S";
            if (isMe) {
                dir = _directionFromDelta(gameState.lastDirection.dr, gameState.lastDirection.dc) || "S";
            } else {
                // 尝试从其他玩家移动历史推导方向
                dir = _playerDirections?.[name] || "S";
            }

            // 使用角色精灵绘制（内部会正确解析到实际资产）
            const img = _getSpriteImage(charId);
            const config = _getSpriteConfig(charId);
            _drawCharacterSprite(ctx, img, config, charId, name, dir, isMoving, px + cellSize / 2, py + cellSize / 2, cellSize);

            const emote = playerEmotes[name];
            if (emote && emote.until > Date.now()) {
                drawFloatingEmote(emote.icon, px + cellSize / 2, py - cellSize * 0.15);
            } else if (emote) {
                delete playerEmotes[name];
            }
        }
    });

    if (!isDark || compassReveal || isCellVisible(startRow, startCol)) {
        drawStartMarker(startRow, startCol, true);
    }
}

function drawStartMarker(row, col, overlay = false) {
    const sx = (2 * col + 1) * cellSize;
    const sy = (2 * row + 1) * cellSize;
    const cx = sx + cellSize / 2;
    const cy = sy + cellSize / 2;
    ctx.save();
    if (!overlay) {
        ctx.fillStyle = "rgba(16, 185, 129, 0.22)";
        ctx.strokeStyle = "rgba(16, 185, 129, 0.9)";
        ctx.lineWidth = Math.max(1.5, cellSize * 0.06);
        ctx.beginPath();
        ctx.roundRect(sx + cellSize * 0.08, sy + cellSize * 0.08, cellSize * 0.84, cellSize * 0.84, Math.max(4, cellSize * 0.16));
        ctx.fill();
        ctx.stroke();
        ctx.font = `${Math.max(12, cellSize * 0.52)}px Arial`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("🏠", cx, cy);
    } else {
        const badgeW = Math.max(24, cellSize * 0.92);
        const badgeH = Math.max(14, cellSize * 0.36);
        const bx = sx + cellSize * 0.04;
        const by = sy + cellSize * 0.04;
        ctx.fillStyle = "rgba(16, 185, 129, 0.96)";
        ctx.strokeStyle = "rgba(255, 255, 255, 0.95)";
        ctx.lineWidth = Math.max(1, cellSize * 0.04);
        ctx.beginPath();
        ctx.roundRect(bx, by, badgeW, badgeH, Math.max(5, badgeH * 0.42));
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#ffffff";
        ctx.font = `700 ${Math.max(9, cellSize * 0.2)}px Arial`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("起点", bx + badgeW / 2, by + badgeH / 2);
    }
    ctx.restore();
}

function handleMoveRejected(data) {
    const rejectedBlink = gameState.pendingBlink;
    gameState.pendingMoveTarget = null;
    gameState.pendingMoveUntil = 0;
    gameState.pendingBlink = false;
    if (rejectedBlink) {
        const sprint = gameState.equipment?.sprint_shoes;
        if (sprint) sprint.uses = Math.min(3, (sprint.uses || 0) + 1);
        gameState.sprintCooldown = null;
        gameState.sprintBoost = false;
        gameState.sprintInvincible = false;
        if (gameState.sprintBoostTimer) {
            clearTimeout(gameState.sprintBoostTimer);
            gameState.sprintBoostTimer = null;
        }
        renderBuffStatus();
    }
    if (data && data.reason) {
        showToast(`移动失败：${data.reason}`, "error");
    }
}

function drawPlayerAvatar(cx, cy, skin, baseColor) {
    const r = cellSize * 0.35;
    ctx.save();
    ctx.lineWidth = Math.max(1.4, cellSize * 0.08);
    if (skin === "skin_shadow") {
        ctx.fillStyle = "#0f172a";
        ctx.strokeStyle = "#38bdf8";
        ctx.beginPath();
        ctx.moveTo(cx, cy - r * 1.05);
        ctx.quadraticCurveTo(cx + r, cy - r * 0.35, cx + r * 0.72, cy + r);
        ctx.lineTo(cx - r * 0.72, cy + r);
        ctx.quadraticCurveTo(cx - r, cy - r * 0.35, cx, cy - r * 1.05);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#7dd3fc";
        ctx.fillRect(cx - r * 0.42, cy - r * 0.18, r * 0.28, r * 0.12);
        ctx.fillRect(cx + r * 0.14, cy - r * 0.18, r * 0.28, r * 0.12);
    } else if (skin === "skin_starlight") {
        const grd = ctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r);
        grd.addColorStop(0, "#fef3c7");
        grd.addColorStop(0.55, "#f59e0b");
        grd.addColorStop(1, "#7c2d12");
        ctx.fillStyle = grd;
        ctx.strokeStyle = "#fde68a";
        ctx.beginPath();
        for (let i = 0; i < 10; i++) {
            const a = -Math.PI / 2 + i * Math.PI / 5;
            const rr = i % 2 ? r * 0.58 : r;
            ctx.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr);
        }
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
    } else if (skin === "skin_ranger") {
        ctx.fillStyle = "#064e3b";
        ctx.strokeStyle = "#34d399";
        ctx.beginPath();
        ctx.ellipse(cx, cy, r * 0.78, r, -0.32, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#a7f3d0";
        ctx.beginPath();
        ctx.arc(cx + r * 0.16, cy - r * 0.12, r * 0.34, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#10b981";
        ctx.beginPath();
        ctx.moveTo(cx - r * 0.55, cy + r * 0.65);
        ctx.lineTo(cx + r * 0.65, cy - r * 0.55);
        ctx.stroke();
    } else {
        ctx.fillStyle = baseColor;
        ctx.strokeStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.font = `${Math.max(10, cellSize * 0.42)}px Arial`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("●", cx, cy);
    }
    ctx.restore();
}

function drawFloatingEmote(icon, cx, cy) {
    ctx.save();
    ctx.font = `${Math.max(16, cellSize * 0.7)}px Arial`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(13,17,23,.82)";
    ctx.beginPath();
    ctx.roundRect(cx - cellSize * 0.55, cy - cellSize * 0.62, cellSize * 1.1, cellSize * 0.88, 8);
    ctx.fill();
    ctx.fillText(icon, cx, cy - cellSize * 0.18);
    ctx.restore();
}

function isCellVisible(r, c) {
    if (!gameState.mode || !gameState.mode.includes("黑暗") || !gameState.playerPos) return true;
    const dist = Math.sqrt((r - gameState.playerPos[0]) ** 2 + (c - gameState.playerPos[1]) ** 2);
    return dist <= gameState.viewRange;
}

function formatTime(seconds) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function handleKeyDown(e) {
    if (!e) return;

    const tag = (e.target && e.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;

    const key = typeof e.key === "string" ? e.key : "";
    const keyLower = key.toLowerCase();

    if (keyLower === "m") {
        e.preventDefault();
        toggleBgmByHotkey();
        return;
    }

    if (!gameState.isPlaying) return;

    if (keyLower === "p") {
        e.preventDefault();
        const nextPaused = !gameState.isPaused;
        if (socket && currentRoom) {
            socket.emit("pause_game", { paused: nextPaused });
        } else {
            handleGamePaused({ paused: nextPaused, username: currentUser });
        }
        return;
    }

    if (keyLower === "q") {
        e.preventDefault();
        qHeld = true;
        showEmoteWheel();
        return;
    }

    if (keyLower === "g") {
        if (!isEquipped("power_arm") || !gameState.equipment?.power_arm) return;
        e.preventDefault();
        if (gHeld) return; // already held
        gHeld = true;
        clearTimeout(gHoldTimer);
        gHoldTimer = setTimeout(() => {
            if (gHeld) {
                showPowerArmWheel();
            }
        }, 200); // 200ms long press
        return;
    }

    // 轮盘打开时的按键控制
    const wheel = document.getElementById("power-arm-wheel");
    if (wheel && wheel.classList.contains("open")) {
        if (key === "Enter") {
            e.preventDefault();
            onPowerArmConfirm();
            return;
        }
        if (key === "Escape") {
            e.preventDefault();
            onPowerArmCancel();
            return;
        }
        if (keyLower === "w" || key === "ArrowUp") {
            e.preventDefault();
            onPowerArmDir(-1, 0);
            return;
        }
        if (keyLower === "s" || key === "ArrowDown") {
            e.preventDefault();
            onPowerArmDir(1, 0);
            return;
        }
        if (keyLower === "a" || key === "ArrowLeft") {
            e.preventDefault();
            onPowerArmDir(0, -1);
            return;
        }
        if (keyLower === "d" || key === "ArrowRight") {
            e.preventDefault();
            onPowerArmDir(0, 1);
            return;
        }
        // 其他按键取消轮盘
        e.preventDefault();
        return;
    }

    if (qHeld && ["1", "2", "3", "4", "5", "6"].includes(key)) {
        e.preventDefault();
        sendGameEmoteByKey(key);
        return;
    }

    if (keyLower === "r") {
        e.preventDefault();
        resetGame();
        return;
    }

    if (keyLower === "t") {
        e.preventDefault();
        cycleTheme();
        render();
        return;
    }

    if (keyLower === "e") {
        e.preventDefault();
        useSprintShoes();
        return;
    }

    if (keyLower === "h") {
        e.preventDefault();
        useHammer();
        return;
    }

    if (gameState.isPaused) return;

    let dr = 0, dc = 0;
    if (keyLower === "w" || key === "ArrowUp") dr = -1;
    if (keyLower === "s" || key === "ArrowDown") dr = 1;
    if (keyLower === "a" || key === "ArrowLeft") dc = -1;
    if (keyLower === "d" || key === "ArrowRight") dc = 1;

    if (dr !== 0 || dc !== 0) {
        e.preventDefault();
        gameState.lastDirection = { dr, dc };
        movePlayer(dr, dc);
    }
}

function movePlayer(dr, dc, options = {}) {
    if (!gameState.playerPos || !gameState.maze) return;
    if (gameState.pendingBlink && Date.now() < gameState.pendingMoveUntil) return;
    const distance = Math.max(1, options.distance || 1);
    let moved = false;

    for (let step = 0; step < distance; step++) {
        const newR = gameState.playerPos[0] + dr;
        const newC = gameState.playerPos[1] + dc;

        if (!canMove(gameState.playerPos[0], gameState.playerPos[1], dr, dc)) {
            if (!moved) soundSystem.playHitWall();
            break;
        }

        const isOnline = socket && currentRoom && !gameState.isSolo;
        if (isOnline) {
            socket.emit("player_move", { dr: dr, dc: dc });
        }

        if (isOnline) {
            gameState.playerPos = [newR, newC];
            if (gameState.players && currentUser) {
                gameState.players[currentUser] = [newR, newC];
            }
            gameState.steps++;
            gameState.lastLocalMoveAt = Date.now();
            _playerDirections[currentUser] = _directionFromDelta(dr, dc) || "S";
            updatePlayerMoveTime(currentUser);
            gameState.pendingMoveTarget = [newR, newC];
            gameState.pendingMoveUntil = Date.now() + 1800;
            playerStats.totalSteps = (playerStats.totalSteps || 0) + 1;
            saveStats();
            soundSystem.playMove();
            render();
            moved = true;
            continue;
        }

        gameState.playerPos = [newR, newC];
        _playerDirections[currentUser] = _directionFromDelta(dr, dc) || "S";
        updatePlayerMoveTime(currentUser);
        gameState.steps++;
        playerStats.totalSteps = (playerStats.totalSteps || 0) + 1;
        saveStats();
        soundSystem.playMove();
        moved = true;

        const hitObstacle = gameState.isSolo ? checkObstacleCollision() : false;
        if (!hitObstacle) {
            collectLocalItemAt(newR, newC);
            if (newR === gameState.maze.end[0] && newC === gameState.maze.end[1]) {
                gameOver(true);
                break;
            }
        } else {
            break;
        }
    }

    if (moved) render();
}

function canMove(r, c, dr, dc) {
    const grid = gameState.maze.grid;
    const newR = r + dr;
    const newC = c + dc;
    if (newR < 0 || newR >= gameState.maze.rows || newC < 0 || newC >= gameState.maze.cols) {
        return false;
    }
    if (isDynamicBlocked(newR, newC)) {
        return false;
    }
    const wallR = 2 * r + 1 + dr;
    const wallC = 2 * c + 1 + dc;

    if (wallR < 0 || wallR >= grid.length || wallC < 0 || wallC >= grid[0].length) {
        return false;
    }

    return grid[wallR][wallC] === 0;
}

function handleGamePaused(data) {
    const now = Date.now();
    const nextPaused = !!data.paused;
    if (Number.isFinite(Number(data.elapsed_time))) {
        gameState.elapsedTime = Math.max(0, Number(data.elapsed_time));
        gameState.startTime = now - gameState.elapsedTime * 1000;
    } else if (!nextPaused && gameState.pauseStartedAt) {
        gameState.startTime += now - gameState.pauseStartedAt;
    }
    gameState.pauseStartedAt = nextPaused ? now : null;
    gameState.isPaused = nextPaused;
    updateGameUI();
    showToast(gameState.isPaused ? `${data.username || "玩家"} 暂停了游戏` : "游戏继续");
}

function handleGameEmote(data) {
    if (!data || !data.username || !data.emote) return;
    playerEmotes[data.username] = { icon: data.emote, until: Date.now() + 2600 };
    render();
}

function getTimerWallCells() {
    if (!gameState.timerWallsVisible) return [];
    return (gameState.timerWalls || []).flat();
}

function isDynamicBlocked(r, c) {
    if (getTimerWallCells().some(cell => cell[0] === r && cell[1] === c)) return true;
    return Object.entries(gameState.players || {}).some(([name, pos]) =>
        name !== currentUser && pos && pos[0] === r && pos[1] === c
    );
}

function checkObstacleCollision() {
    // 闪烁无敌时免疫障碍物碰撞
    if (gameState.sprintInvincible) {
        return false;
    }

    for (const obs of gameState.obstacles) {
        if (obs[0] === gameState.playerPos[0] && obs[1] === gameState.playerPos[1]) {
            // 检查护盾
            if (gameState.shieldActive) {
                gameState.shieldActive = false;
                showToast("🛡️ 护盾抵挡了障碍物碰撞！", "info");
                soundSystem.playAchievement();
                return false;
            }
            showToast("撞到障碍物了！重置到起点", "error");
            gameState.playerPos = [...gameState.maze.start];
            if (gameState.players && currentUser) {
                gameState.players[currentUser] = [...gameState.maze.start];
            }
            soundSystem.playHitWall();
            return true;
        }
    }
    return false;
}

function collectLocalItemAt(r, c) {
    const item = (gameState.items || []).find(it => !it.collected && it.pos && it.pos[0] === r && it.pos[1] === c);
    if (!item) return;
    item.collected = true;
    handleItemCollected({
        username: currentUser,
        item,
        items: gameState.items,
        extra: item.effect === "protect" ? { shield_active: true } : {},
    });
}

function getFacingInfo(dr, dc) {
    const dir = (dr !== undefined && dc !== undefined)
        ? { dr, dc }
        : (gameState.lastDirection || { dr: 0, dc: 1 });
    if (!gameState.playerPos || !gameState.maze) return null;
    const r = gameState.playerPos[0];
    const c = gameState.playerPos[1];
    const nr = r + dir.dr;
    const nc = c + dir.dc;
    if (nr < 0 || nr >= gameState.maze.rows || nc < 0 || nc >= gameState.maze.cols) return null;
    return {
        dr: dir.dr,
        dc: dir.dc,
        target: [nr, nc],
        wall: [2 * r + 1 + dir.dr, 2 * c + 1 + dir.dc],
    };
}

function applyLocalEquipmentUse(payload, dr, dc) {
    const info = getFacingInfo(dr, dc);
    if (!info) return false;
    const grid = gameState.maze.grid;
    const [wr, wc] = info.wall;
    const [tr, tc] = info.target;

    if (payload.item === "hammer") {
        const obsIndex = (gameState.obstacles || []).findIndex(obs => obs[0] === tr && obs[1] === tc);
        if (obsIndex >= 0) {
            gameState.obstacles.splice(obsIndex, 1);
            return true;
        }
        if (grid[wr] && grid[wr][wc] === 1) {
            grid[wr][wc] = 0;
            return true;
        }
        return false;
    }

    if (payload.item === "power_arm" && payload.action === "pickup") {
        if (grid[wr] && grid[wr][wc] === 1) {
            grid[wr][wc] = 0;
            return true;
        }
        return false;
    }

    if (payload.item === "power_arm" && payload.action === "place") {
        if (grid[wr] && grid[wr][wc] === 0) {
            grid[wr][wc] = 1;
            return true;
        }
        return false;
    }

    return false;
}

function emitEquipmentUse(payload, dr, dc) {
    if (socket && currentRoom && !gameState.isSolo) {
        socket.emit("equipment_use", {
            ...payload,
            dr: dr ?? gameState.lastDirection?.dr ?? 0,
            dc: dc ?? gameState.lastDirection?.dc ?? 0,
        });
    }
}

function useSprintShoes() {
    const sprint = gameState.equipment?.sprint_shoes;
    if (!isEquipped("sprint_shoes") || !sprint) {
        showToast("闪烁冲刺靴未装备", "error");
        return;
    }
    if (gameState.isPaused) return;

    // 冷却中检查
    if (gameState.sprintCooldown && Date.now() < gameState.sprintCooldown) {
        const remaining = Math.ceil((gameState.sprintCooldown - Date.now()) / 1000);
        showToast(`冷却中... ${remaining}秒`, "info");
        return;
    }

    if (sprint.uses <= 0) {
        showToast("次数用完了！", "error");
        return;
    }

    const { dr, dc } = gameState.lastDirection;
    const { rows, cols } = gameState.maze;
    const [cr, cc] = gameState.playerPos;

    // 闪烁突进：计算3格后的目标位置（可穿墙）
    const blinkDist = 3;
    let targetR = cr + dr * blinkDist;
    let targetC = cc + dc * blinkDist;

    // 穿墙逻辑：如果超出边界，从另一边出来
    if (targetR < 0 || targetR >= rows) {
        // 垂直穿墙
        targetR = targetR < 0 ? rows - 1 : 0;
    }
    if (targetC < 0 || targetC >= cols) {
        // 水平穿墙
        targetC = targetC < 0 ? cols - 1 : 0;
    }

    // 闪烁期间无敌标记
    gameState.sprintInvincible = true;

    const isOnline = socket && currentRoom && !gameState.isSolo;
    if (!isOnline) {
        gameState.playerPos = [targetR, targetC];
        if (gameState.players && currentUser) {
            gameState.players[currentUser] = [targetR, targetC];
        }
    }

    sprint.uses--;

    // 联机同步
    if (isOnline) {
        gameState.pendingMoveTarget = [targetR, targetC];
        gameState.pendingMoveUntil = Date.now() + 1800;
        gameState.pendingBlink = true;
        socket.emit("player_move", {
            dr,
            dc,
            r: targetR,
            c: targetC,
            is_blink: true,
            from_r: cr,
            from_c: cc
        });
    }

    // 触发加速冲刺：闪烁后3秒内速度翻倍
    gameState.sprintBoost = true;
    const boostDuration = 3000; // 3秒
    if (gameState.sprintBoostTimer) clearTimeout(gameState.sprintBoostTimer);
    gameState.sprintBoostTimer = setTimeout(() => {
        gameState.sprintBoost = false;
        gameState.moveSpeed = 1;
        renderBuffStatus();
    }, boostDuration);

    // 闪烁无敌持续300ms
    setTimeout(() => {
        gameState.sprintInvincible = false;
    }, 300);

    // 设置冷却（5秒）
    gameState.sprintCooldown = Date.now() + 5000;

    // 关闭无敌后重置冷却显示
    setTimeout(() => {
        if (!gameState.sprintCooldown || Date.now() >= gameState.sprintCooldown) {
            gameState.sprintCooldown = null;
        }
    }, 5100);

    // 步数只计算闪烁为1步
    if (!isOnline) {
        gameState.steps += 1;
    }

    showToast("⚡ 闪烁突进！可穿墙！加速冲刺中！", "success");
    soundSystem.playSprint();

    renderBuffStatus();
    render();

    // 检查终点
    if (gameState.isSolo) {
        collectLocalItemAt(targetR, targetC);
        if (targetR === gameState.maze.end[0] && targetC === gameState.maze.end[1]) {
            gameOver(true);
        }
    }
}

function useHammer() {
    const hammer = gameState.equipment?.hammer;
    if (!isEquipped("hammer") || !hammer || hammer.uses <= 0) {
        showToast("破墙锤没有装备或次数用完了", "error");
        return;
    }
    showPowerArmWheel("hammer");
}

function usePowerArm() {
    // 已废弃：改用长按 G 弹出方向轮盘
}

// 巨力臂方向选择处理（dr, dc 由轮盘/WASD显式传入，不依赖移动方向）
function handlePowerArmDirection(dr, dc) {
    const power = gameState.equipment?.power_arm;
    if (!power) return;

    if (power.carryingWall) {
        const ok = applyLocalEquipmentUse({ item: "power_arm", action: "place" }, dr, dc);
        if (!ok) {
            showToast("该方向不能放置墙块", "error");
            return;
        }
        power.carryingWall = false;
        emitEquipmentUse({ item: "power_arm", action: "place" }, dr, dc);
        showToast("🦾 墙块已放置！", "success");
        soundSystem.playAchievement();
    } else {
        if (power.uses <= 0) {
            showToast("巨力臂次数用完了", "error");
            return;
        }
        const ok = applyLocalEquipmentUse({ item: "power_arm", action: "pickup" }, dr, dc);
        if (!ok) {
            showToast("该方向没有可拾取的墙块", "error");
            return;
        }
        power.uses--;
        power.carryingWall = true;
        emitEquipmentUse({ item: "power_arm", action: "pickup" }, dr, dc);
        showToast("🦾 已拾取墙块！长按 G 放置", "success");
        soundSystem.playAchievement();
    }

    renderBuffStatus();
    render();
}


function resetGame() {
    if (!gameState.maze) return;
    if (socket && currentRoom && !gameState.isSolo) {
        gameState.resetPending = true;
        gameState.playerPos = [...gameState.maze.start];
        if (gameState.players && currentUser) {
            gameState.players[currentUser] = [...gameState.maze.start];
        }
        gameState.steps = 0;
        render();
        socket.emit("reset_position", {});
        playerStats.resetCount = (playerStats.resetCount || 0) + 1;
        saveStats();
        showToast("已重置");
        return;
    }
    gameState.playerPos = [...gameState.maze.start];
    if (gameState.players && currentUser) {
        gameState.players[currentUser] = [...gameState.maze.start];
    }
    gameState.steps = 0;
    gameState.startTime = Date.now();
    playerStats.resetCount = (playerStats.resetCount || 0) + 1;
    saveStats();
    render();
    showToast("已重置");
}

function handleKeyUp(e) {
    if (!e) return;

    const key = typeof e.key === "string" ? e.key : "";
    const keyLower = key.toLowerCase();

    if (keyLower === "q") {
        qHeld = false;
        hideEmoteWheelSoon();
    }
    if (keyLower === "g") {
        clearTimeout(gHoldTimer);
        gHeld = false;
        hidePowerArmWheelSoon();
    }
}

function gameOver(isWin) {
    gameState.isPlaying = false;
    cancelAnimationFrame(animationFrame);

    const myScore = gameState.playerScores[currentUser] || {};
    myScore.time_sec = roundTime(gameState.elapsedTime);
    myScore.steps = gameState.steps;
    myScore.finished = !!isWin;
    gameState.playerScores[currentUser] = myScore;

    if (isWin) {
        soundSystem.playWin();
        if (socket) {
            socket.emit("submit_room_score", {
                time_sec: gameState.elapsedTime,
                steps: gameState.steps
            });
        }
    } else {
        soundSystem.playLose();
    }

    showGameOver({
        winner: isWin ? currentUser : null,
        scores: isWin ? [{ username: currentUser, time_sec: myScore.time_sec, steps: myScore.steps }] : [],
        player_scores: gameState.playerScores,
    });
}

function roundTime(value) {
    return Math.round((Number(value) || 0) * 100) / 100;
}

function showGameOver(data) {
    const modal = document.getElementById("game-over-modal");
    const title = document.getElementById("game-over-title");
    const resultEl = document.getElementById("go-result");
    const timeEl = document.getElementById("go-time");
    const stepsEl = document.getElementById("go-steps");
    const sizeEl = document.getElementById("go-size");
    const algoEl = document.getElementById("go-algo");
    const unlockedEl = document.getElementById("unlocked-achievements");

    if (data.player_scores) {
        gameState.playerScores = data.player_scores;
    }
    const winner = data.winner || null;
    const isWinner = !!winner && winner === currentUser;
    const myScore = gameState.playerScores[currentUser] || { time_sec: gameState.elapsedTime, steps: gameState.steps, finished: false };
    const myFinished = !!myScore.finished;

    if (winner) {
        title.textContent = isWinner ? "🎉 恭喜通关！第 1 名" : `🏁 ${winner} 率先通关`;
        title.style.color = isWinner ? "#3fb950" : "#f0c040";
        resultEl.textContent = isWinner ? "第 1 名，已通关" : "当前玩家本局未通关";
    } else {
        title.textContent = "⏰ 时间到！";
        title.style.color = "#f85149";
        resultEl.textContent = myFinished ? "已通关" : "未通关";
    }
    timeEl.textContent = myFinished ? formatTime(myScore.time_sec) : "未通关";
    stepsEl.textContent = myScore.steps ?? gameState.steps ?? 0;

    const config = (currentRoom && currentRoom.config) || gameState.config || {};
    const rows = config.rows || (gameState.maze && gameState.maze.rows) || "?";
    const cols = config.cols || (gameState.maze && gameState.maze.cols) || "?";
    sizeEl.textContent = `${rows}×${cols}`;
    algoEl.textContent = config.algorithm || "未知";
    renderGameOverPlayerStatuses(data);

    let unlocked = [];
    const rewardKey = `${winner || "none"}|${currentUser || "guest"}|${myScore.time_sec || 0}|${myScore.steps || 0}`;
    const canGrantWinRewards = isWinner && myFinished && gameState.gameEndRewardKey !== rewardKey;
    if (canGrantWinRewards) {
        gameState.gameEndRewardKey = rewardKey;
        if (!gameState.isSolo) {
            soundSystem.playWin();
        }
        unlocked = checkAchievements(myScore);
        const reward = awardCoins(myScore);
        if (reward > 0) {
            showToast(`🪙 本局获得 ${reward} 金币`, "success");
        }
    }
    if (unlocked.length > 0) {
        soundSystem.playAchievement();
        unlockedEl.innerHTML = `
            <h4>🎊 解锁成就！</h4>
            ${unlocked.map(a => `<div class="achievement-badge">${a.icon} ${a.name}</div>`).join("")}
        `;
    } else {
        unlockedEl.innerHTML = "";
    }

    // 只有房主可以修改配置
    const goEditBtn = document.getElementById("go-edit-config");
    if (goEditBtn) {
        goEditBtn.style.display = (!gameState.isSolo && isHost) ? "" : "none";
    }
    // 隐藏配置编辑面板
    const goCfgPanel = document.getElementById("game-over-config");
    if (goCfgPanel) goCfgPanel.style.display = "none";

    modal.style.display = "flex";
}

function renderGameOverPlayerStatuses(data) {
    const box = document.getElementById("game-over-player-statuses");
    if (!box) return;

    const playerScores = data.player_scores || gameState.playerScores || {};
    const rankByName = {};
    (data.scores || []).forEach((score, index) => {
        if (score && score.username) {
            rankByName[score.username] = index + 1;
        }
    });

    const names = Object.keys(playerScores);
    (data.scores || []).forEach(score => {
        if (score && score.username && !names.includes(score.username)) {
            names.push(score.username);
        }
    });

    if (!names.length) {
        box.innerHTML = "";
        return;
    }

    const winner = data.winner || null;
    box.innerHTML = names.map(name => {
        const score = playerScores[name] || {};
        const finished = !!score.finished;
        const rank = rankByName[name];
        const isWinner = name === winner;
        const isMe = name === currentUser;
        const status = isWinner ? "第 1 名 · 已通关" : finished ? "已通关" : "未通关";
        const time = finished ? `用时 ${formatTime(score.time_sec || 0)}` : "";
        const steps = `步数 ${score.steps ?? 0}`;
        return `
            <div class="go-player-row ${isWinner ? 'winner' : ''} ${isMe ? 'me' : ''}">
                <div>
                    <div class="go-player-main">${escapeHtml(name)}${isMe ? '（你）' : ''}</div>
                    <div>${status}</div>
                </div>
                <div class="go-player-meta">${[time, steps].filter(Boolean).join("<br>")}</div>
            </div>
        `;
    }).join("");
}

function checkAchievements(score) {
    const unlocked = [];
    const hasFirstWin = playerAchievements.includes("first_win");
    const achievementConfig = (currentRoom && currentRoom.config) || gameState.config || {};

    if (!hasFirstWin) {
        unlockAchievement("first_win");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "first_win"));
    }

    playerStats.totalWins = (playerStats.totalWins || 0) + 1;

    if (score.time_sec <= 60 && !playerAchievements.includes("speed_demon")) {
        unlockAchievement("speed_demon");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "speed_demon"));
    }

    if (gameState.mode.includes("黑暗") && !playerAchievements.includes("dark_walker")) {
        unlockAchievement("dark_walker");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "dark_walker"));
    }

    if (gameState.mode.includes("限时") && !playerAchievements.includes("time_warrior")) {
        unlockAchievement("time_warrior");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "time_warrior"));
    }

    if (gameState.mode.includes("黑暗") && gameState.mode.includes("限时") && !playerAchievements.includes("extreme")) {
        unlockAchievement("extreme");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "extreme"));
    }

    if (achievementConfig.rows >= 30 && achievementConfig.cols >= 30 && !playerAchievements.includes("big_maze")) {
        unlockAchievement("big_maze");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "big_maze"));
    }

    if (playerStats.totalSteps >= 1000 && !playerAchievements.includes("long_walk")) {
        unlockAchievement("long_walk");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "long_walk"));
    }

    if (playerStats.totalWins >= 10 && !playerAchievements.includes("persistent")) {
        unlockAchievement("persistent");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "persistent"));
    }

    const algo = achievementConfig.algorithm;
    playerStats.algorithmsUsed = playerStats.algorithmsUsed || [];
    if (algo && !playerStats.algorithmsUsed.includes(algo)) {
        playerStats.algorithmsUsed.push(algo);
    }
    if (playerStats.algorithmsUsed.length >= 3 && !playerAchievements.includes("algorithm_all")) {
        unlockAchievement("algorithm_all");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "algorithm_all"));
    }

    if (!playerStats.resetCount && !playerAchievements.includes("perfect_run")) {
        unlockAchievement("perfect_run");
        unlocked.push(ACHIEVEMENTS.find(a => a.id === "perfect_run"));
    }

    saveStats();
    updateMyAchievements();
    return unlocked;
}

function unlockAchievement(id) {
    if (!playerAchievements.includes(id)) {
        playerAchievements.push(id);
        saveAchievements();
    }
}

function closeGameOver() {
    if (currentRoom) {
        socket.emit("leave_room_req", {});
    }
    _returnToLobby();
}

function playAgainSame() {
    document.getElementById("game-over-modal").style.display = "none";
    if (gameState.isSolo) {
        showSoloModal();
        return;
    }
    if (isHost) {
        socket.emit("reset_game", {});
    } else {
        showToast("等待房主重置游戏...");
    }
}

function toggleGameOverConfig() {
    const panel = document.getElementById("game-over-config");
    if (!panel) return;
    const isVisible = panel.style.display !== "none";
    panel.style.display = isVisible ? "none" : "block";

    if (!isVisible) {
        // 预填当前房间配置
        const cfg = (currentRoom && currentRoom.config) || {};
        const nameEl = document.getElementById("go-cfg-name");
        const modeEl = document.getElementById("go-cfg-mode");
        const timeEl = document.getElementById("go-cfg-time");
        const timeRow = document.getElementById("go-cfg-time-row");
        const dynamicEl = document.getElementById("go-cfg-dynamic");
        const maxEl = document.getElementById("go-cfg-max-players");

        if (nameEl && currentRoom) nameEl.value = currentRoom.name || "";
        if (modeEl && cfg.mode) {
            modeEl.value = cfg.mode;
            // 同步时间行显示
            if (timeRow) timeRow.style.display = (cfg.mode || "").includes("限时") ? "block" : "none";
        }
        if (timeEl && cfg.time_limit) timeEl.value = cfg.time_limit;
        if (dynamicEl && cfg.dynamic) dynamicEl.value = cfg.dynamic;
        if (maxEl) maxEl.value = (cfg.max_players != null) ? cfg.max_players : 4;
    }
}

function applyGameOverConfig() {
    const panel = document.getElementById("game-over-config");
    if (!panel) return;

    const name = document.getElementById("go-cfg-name")?.value?.trim() || (currentRoom?.name || "");
    const mode = document.getElementById("go-cfg-mode")?.value || "普通模式";
    const timeLimit = mode.includes("限时") ? parseInt(document.getElementById("go-cfg-time")?.value) || 120 : null;
    const dynamic = document.getElementById("go-cfg-dynamic")?.value || "none";
    const maxPlayers = parseInt(document.getElementById("go-cfg-max-players")?.value) || 4;

    socket.emit("reset_game", {
        config: {
            name: name,
            mode: mode,
            time_limit: timeLimit,
            dynamic: dynamic,
            max_players: maxPlayers,
        }
    });
    panel.style.display = "none";
    document.getElementById("game-over-modal").style.display = "none";
    showToast("配置已更新，游戏已重置", "success");
}

function onGoCfgModeChange() {
    const mode = document.getElementById("go-cfg-mode")?.value || "";
    const timeRow = document.getElementById("go-cfg-time-row");
    if (timeRow) timeRow.style.display = mode.includes("限时") ? "block" : "none";
}
function returnToLobbyFromGameOver() {
    if (currentRoom) {
        socket.emit("leave_room_req", {});
    }
    _returnToLobby();
}

// 保留旧函数名兼容
function restartGame() { playAgainSame(); }
function closeGameOver() { returnToLobbyFromGameOver(); }

function handleGameReset(room) {
    currentRoom = room;
    gameState.isPlaying = false;
    cancelAnimationFrame(animationFrame);
    document.getElementById("game-panel").style.display = "none";
    document.getElementById("game-over-modal").style.display = "none";
    document.getElementById("lobby-panel").style.display = "block";
    document.getElementById("no-room").style.display = "none";
    document.getElementById("room-detail").style.display = "block";
    updateRoomDetail();
    showToast("房间已重置，等待开始新局");
}

function cycleTheme() {
    gameState.currentTheme = (gameState.currentTheme + 1) % THEMES.length;
    settings.currentTheme = gameState.currentTheme;
    settings.useCustomTheme = false;
    const customToggle = document.getElementById("use-custom-theme");
    if (customToggle) customToggle.checked = false;
    saveSettings();
    renderThemeGrid();
    showToast(`切换到「${THEMES[gameState.currentTheme].name}」主题`);
}

function renderThemeGrid() {
    const grid = document.getElementById("theme-grid");
    grid.innerHTML = THEMES.map((t, i) => `
        <div class="theme-card ${i === (settings.currentTheme || 0) ? 'selected' : ''}"
             onclick="selectTheme(${i})">
            <div class="theme-preview" style="background: linear-gradient(135deg, ${t.wall}, ${t.path});"></div>
            <div class="theme-name">${t.name}</div>
        </div>
    `).join("");
}

function selectTheme(i) {
    settings.currentTheme = i;
    gameState.currentTheme = i;
    settings.useCustomTheme = false;
    const customToggle = document.getElementById("use-custom-theme");
    if (customToggle) customToggle.checked = false;
    saveSettings();
    renderThemeGrid();
    if (gameState.isPlaying) render();
    showToast(`已选择「${THEMES[i].name}」主题`);
}

function showSettings() {
    document.getElementById("settings-modal").style.display = "flex";
    document.getElementById("sound-enabled").checked = settings.soundEnabled !== false;
    document.getElementById("sound-volume").value = (settings.soundVolume || 0.7) * 100;
    document.getElementById("music-enabled").checked = settings.musicEnabled !== false;
    document.getElementById("bgm-preset").value = settings.bgmPreset || "calm";
    document.getElementById("view-range").value = settings.viewRange || 3;
    document.getElementById("lobby-theme-select").value = normalizeLobbyTheme(settings.lobbyTheme);
    document.getElementById("use-custom-theme").checked = settings.useCustomTheme || false;

    // 加载自定义颜色
    if (settings.customTheme) {
        customTheme = {...settings.customTheme};
        document.getElementById("wall-color").value = customTheme.wall;
        document.getElementById("path-color").value = customTheme.path;
        document.getElementById("bg-color").value = customTheme.bg;
        document.getElementById("player-color").value = customTheme.player;
    }

    // 更新主题显示名称
    updateThemeDisplay();

    // 更新主题推荐
    updateThemeRecommendation();
}

function updateThemeDisplay() {
    const container = document.getElementById("theme-display-name");
    if (!container) return;

    const themeId = settings.lobbyTheme || "classic";
    const themeNames = {
        "dawn-garden": "黎明花园",
        "forest-ruins": "森林遗迹",
        "starlight": "星光",
        "snow-minimal": "雪境",
        "sunset-town": "黄昏小镇",
        "classic": "经典暗色"
    };

    container.innerHTML = `<span class="theme-display-name ${themeId}">${themeNames[themeId] || "经典暗色"}</span>`;
}

function updateThemeRecommendation() {
    const container = document.getElementById("theme-recommendation");
    if (!container) return;

    const recommended = getRecommendedCanvasTheme(settings.lobbyTheme);
    if (!recommended) {
        container.style.display = "none";
        return;
    }

    const currentCanvasIndex = settings.currentTheme || 0;
    if (currentCanvasIndex === recommended.index) {
        container.style.display = "none";
        return;
    }

    container.style.display = "flex";
    container.innerHTML = `
        <span class="rec-icon">💡</span>
        <span class="rec-text">
            搭配「<strong style="color: var(--accent);">${recommended.name}</strong>」迷宫主题效果更佳
        </span>
        <button class="rec-btn" onclick="applyRecommendedTheme(); closeSettings();">应用推荐</button>
    `;
}

function normalizeLobbyTheme(themeId) {
    return LOBBY_THEME_IDS.includes(themeId) ? themeId : "classic";
}

/* ─── 大厅主题 → 迷宫画布主题智能联动映射 ─────────────────── */
const LOBBY_TO_CANVAS_THEMES = {
    "dawn-garden":   2,  // 森林
    "forest-ruins":  2,  // 森林
    "starlight":     1,  // 暗夜
    "snow-minimal":  3,  // 海洋
    "sunset-town":   4,  // 沙漠（黄昏小镇配沙漠也很有意境）
    "classic":       0   // 经典
};

function applyLobbyTheme(themeId, persist = false) {
    const normalized = normalizeLobbyTheme(themeId);
    settings.lobbyTheme = normalized;
    document.body.dataset.lobbyTheme = normalized;
    if (persist) {
        localStorage.setItem("mazeLobbyTheme", normalized);
        saveSettings();
    }
    return normalized;
}

/**
 * 智能推荐游戏迷宫主题
 * @param {string} lobbyThemeId - 大厅主题ID
 * @returns {{ index: number, name: string, reason: string } | null}
 */
function getRecommendedCanvasTheme(lobbyThemeId) {
    const canvasIndex = LOBBY_TO_CANVAS_THEMES[lobbyThemeId];
    if (canvasIndex === undefined) return null;

    const themeName = THEMES[canvasIndex]?.name;
    if (!themeName) return null;

    const reasonMap = {
        "dawn-garden":  "黎明花园的清新绿意与森林主题相得益彰",
        "forest-ruins": "森林遗迹的深邃绿意延续到迷宫探险中",
        "starlight":    "星光璀璨的夜空与暗夜迷宫完美融合",
        "snow-minimal": "雪境的清冷气质与海洋主题的深邃相配",
        "sunset-town":  "黄昏小镇的暖调与沙漠主题的热烈相呼应",
        "classic":      "经典暗色主题保持原汁原味的游戏体验"
    };

    return {
        index: canvasIndex,
        name: themeName,
        reason: reasonMap[lobbyThemeId] || "智能推荐主题"
    };
}

function changeLobbyTheme() {
    const select = document.getElementById("lobby-theme-select");
    const selected = applyLobbyTheme(select ? select.value : "classic", true);
    if (select) select.value = selected;

    // 获取推荐的游戏主题
    const recommended = getRecommendedCanvasTheme(selected);
    const lobbyThemeNames = {
        "dawn-garden": "黎明花园",
        "forest-ruins": "森林遗迹",
        "starlight": "星光",
        "snow-minimal": "雪境",
        "sunset-town": "黄昏小镇",
        "classic": "经典暗色"
    };
    const currentLobbyName = lobbyThemeNames[selected] || "经典";

    // 实时更新设置面板中的主题显示
    updateThemeDisplay();
    updateThemeRecommendation();

    let toastMsg = `大厅配色已切换为「${currentLobbyName}」`;

    // 如果用户当前没有使用自定义主题，且推荐主题与当前游戏主题不同，则提示推荐
    if (recommended && !settings.useCustomTheme) {
        const currentCanvasIndex = settings.currentTheme || 0;
        if (currentCanvasIndex !== recommended.index) {
            toastMsg += `\n💡 推荐搭配「${recommended.name}」迷宫主题：${recommended.reason}`;
        }
    }

    showToast(toastMsg.replace(/\n/g, ' '));
}

/**
 * 一键应用推荐的游戏主题
 */
function applyRecommendedTheme() {
    const recommended = getRecommendedCanvasTheme(settings.lobbyTheme);
    if (recommended) {
        selectTheme(recommended.index);
    }
}

function toggleCustomTheme() {
    settings.useCustomTheme = document.getElementById("use-custom-theme").checked;
    saveSettings();

    // 如果正在游戏中，重新渲染
    if (gameState.isPlaying) {
        render();
    }

    showToast(settings.useCustomTheme ? "已启用自定义主题" : "已禁用自定义主题");
}

function closeSettings() {
    saveSettings();
    document.getElementById("settings-modal").style.display = "none";
}

function updateCustomSettings() {
    customTheme.wall   = document.getElementById("wall-color").value;
    customTheme.path   = document.getElementById("path-color").value;
    customTheme.bg     = document.getElementById("bg-color").value;
    customTheme.player = document.getElementById("player-color").value;
    customTheme.fog    = customTheme.wall;
    customTheme.end    = customTheme.end || "#3fb950";

    // 更改颜色时自动启用自定义主题
    settings.useCustomTheme = true;
    document.getElementById("use-custom-theme").checked = true;
    settings.customTheme = { ...customTheme };
    saveSettings();

    if (gameState.isPlaying) {
        render();
    }

    showToast("自定义主题已应用！");
}

function toggleSound() {
    settings.soundEnabled = document.getElementById("sound-enabled").checked;
    soundSystem.enabled = settings.soundEnabled;
    saveSettings();
}

function changeVolume() {
    settings.soundVolume = document.getElementById("sound-volume").value / 100;
    soundSystem.volume = settings.soundVolume;
    saveSettings();
}

function updateSettings() {
    settings.viewRange = parseInt(document.getElementById("view-range").value);
    gameState.viewRange = settings.viewRange;
    saveSettings();
    if (gameState.isPlaying) {
        render();
    }
}

function showAchievements() {
    renderAchievementsList();
    document.getElementById("achievements-modal").style.display = "flex";
}

function closeAchievements() {
    document.getElementById("achievements-modal").style.display = "none";
}

function renderAchievementsList() {
    const list = document.getElementById("achievements-list");
    list.innerHTML = ACHIEVEMENTS.map(a => {
        const unlocked = playerAchievements.includes(a.id);
        return `
            <div class="achievement-item ${unlocked ? 'unlocked' : 'locked'}">
                <div class="achievement-icon">${unlocked ? a.icon : '🔒'}</div>
                <div class="achievement-info">
                    <div class="achievement-name">${a.name}</div>
                    <div class="achievement-desc">${a.desc}</div>
                </div>
            </div>
        `;
    }).join("");
}

function updateMyAchievements() {
    const grid = document.getElementById("my-achievements");
    const recent = playerAchievements.slice(-4).reverse();

    if (recent.length === 0) {
        grid.innerHTML = "<p style='color:#8b949e;font-size:12px;'>快去解锁成就吧！</p>";
        return;
    }

    grid.innerHTML = recent.map(id => {
        const a = ACHIEVEMENTS.find(x => x.id === id);
        return `<div class="mini-achievement">${a ? a.icon : '🎯'}</div>`;
    }).join("");
}

function updateWalletUI() {
    const coins = playerStats.coins || 0;
    const wallet = document.getElementById("wallet-badge");
    const shopCoins = document.getElementById("shop-coins");
    if (wallet) wallet.textContent = `🪙 ${coins}`;
    if (shopCoins) shopCoins.textContent = coins;
}

function getOwnedItems() {
    return playerStats.ownedItems || [];
}

function hasItem(id) {
    return id === "default" || getOwnedItems().includes(id);
}

function getEquippedItems() {
    if (!Array.isArray(playerStats.equippedItems)) playerStats.equippedItems = [];
    return playerStats.equippedItems;
}

function isEquipped(id) {
    return getEquippedItems().includes(id);
}

function awardCoins(score) {
    const timeScore = Math.max(5, Math.round(80 - (score.time_sec || 0) / 3));
    const stepScore = Math.max(5, Math.round(60 - (score.steps || 0) / 4));
    const bonus = isEquipped("sprint_shoes") ? 15 : 0;
    const reward = Math.max(10, timeScore + stepScore + bonus);
    playerStats.coins = (playerStats.coins || 0) + reward;
    saveStats();
    updateWalletUI();
    renderShop();
    renderInventory();
    return reward;
}

function getPlayerIcon() {
    if (playerStats.activeSkin === "skin_shadow") return "影刃";
    if (playerStats.activeSkin === "skin_starlight") return "星核";
    if (playerStats.activeSkin === "skin_ranger") return "游侠";
    return "默认";
}

function showShop() {
    renderShop();
    document.getElementById("shop-modal").style.display = "flex";
}

function closeShop() {
    document.getElementById("shop-modal").style.display = "none";
}

function renderShop() {
    const grid = document.getElementById("shop-grid");
    if (!grid) return;
    updateWalletUI();
    grid.innerHTML = SHOP_ITEMS.map(item => {
        const owned = hasItem(item.id);
        const label = owned ? "已入库" : `购买 ${item.price}`;
        const iconHtml = item.img
            ? `<img src="${item.img}" alt="${item.name}" class="shop-icon-img" onerror="this.style.display='none';this.nextSibling && (this.nextSibling.style.display='');">`
            : '';
        const fallbackIcon = `<span class="shop-icon-emoji" style="${item.img ? 'display:none' : ''}">${item.icon}</span>`;
        return `
            <div class="shop-card">
                <div class="shop-icon">${iconHtml}${fallbackIcon}</div>
                <div>
                    <div class="shop-name">${item.name}</div>
                    <div class="shop-desc">${item.desc}</div>
                    <button class="btn-secondary shop-buy ${owned ? 'owned' : ''}" onclick="buyShopItem('${item.id}')">${label}</button>
                </div>
            </div>
        `;
    }).join("");
}

function buyShopItem(id) {
    const item = SHOP_ITEMS.find(x => x.id === id);
    if (!item) return;
    playerStats.ownedItems = getOwnedItems();
    if (hasItem(id)) {
        showInventory();
        showToast(`「${item.name}」已经在仓库里了`, "info");
        return;
    }
    if ((playerStats.coins || 0) < item.price) {
        showToast("金币不够，可以通过通关获得更多金币", "error");
        return;
    }
    playerStats.coins -= item.price;
    playerStats.ownedItems.push(id);
    saveStats();
    updateWalletUI();
    renderShop();
    renderInventory();
    showToast(`已购买「${item.name}」，已放入仓库`, "success");
}

async function openDreamRoom() {
    const modal = document.getElementById("dream-room-modal");
    const charId = _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria");
    const character = CHARACTER_DEFS[charId] || CHARACTER_DEFS.aria;
    const name = document.getElementById("dream-room-character-name");
    if (name) name.textContent = character.name;
    if (modal) modal.style.display = "flex";
    await loadCharacterSprite(charId);
    const canvas = document.getElementById("dream-room-character");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const image = _getSpriteImage(charId);
    const config = _getSpriteConfig(charId);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!image || !config || !config.directions?.S) return;
    const frame = config.directions.S.idle[0];
    const width = config.frame.width;
    const height = config.frame.height;
    const columns = config.sheet.columns;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(
        image,
        (frame % columns) * width,
        Math.floor(frame / columns) * height,
        width,
        height,
        10,
        10,
        160,
        160,
    );
}

function closeDreamRoom() {
    const modal = document.getElementById("dream-room-modal");
    if (modal) modal.style.display = "none";
}

function startDreamMaze() {
    const charId = _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria");
    window.location.href = `/dream-maze?character=${encodeURIComponent(charId)}&mode=single`;
}

function showInventory() {
    renderInventory();
    const modal = document.getElementById("inventory-modal");
    if (modal) modal.style.display = "flex";
}

function closeInventory() {
    const modal = document.getElementById("inventory-modal");
    if (modal) modal.style.display = "none";
    disposeCharacterShowcase();
}

function renderInventory() {
    const equipmentGrid = document.getElementById("inventory-equipment");
    const skinGrid = document.getElementById("inventory-skins");
    const characterGrid = document.getElementById("inventory-characters");
    if (!equipmentGrid || !skinGrid || !characterGrid) return;

    playerStats.ownedItems = getOwnedItems();
    playerStats.equippedItems = getEquippedItems();

    const coinsEl = document.getElementById("inventory-coins");
    const characterNameEl = document.getElementById("inventory-character-name");
    const activeCharacterId = _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria");
    const activeCharacter = CHARACTER_DEFS[activeCharacterId] || CHARACTER_DEFS.aria;
    const activeSkin = SKIN_ITEMS.find(item => item.id === (playerStats.activeSkin || "default")) || SKIN_ITEMS[0];
    const showcaseSkin = SKIN_ITEMS.find(item => item.id === selectedWardrobeSkin) || activeSkin;
    if (coinsEl) coinsEl.textContent = playerStats.coins || 0;
    if (characterNameEl) characterNameEl.textContent = activeCharacter.name;
    renderCharacterWardrobeShowcase(activeCharacter);
    renderSkinShowcase(showcaseSkin);

    const characters = Object.values(CHARACTER_DEFS).filter(item => item && item.id);
    characterGrid.innerHTML = characters.map(item => {
        const active = item.id === activeCharacterId;
        const ready = item.status === "mvp_ready";
        return `
            <div class="inventory-card character-wardrobe-card ${active ? 'active' : ''} ${ready ? '' : 'locked'}">
                <button class="character-preview" data-character-preview="${item.id}"
                        onclick="selectWardrobeCharacter('${item.id}')" ${ready ? '' : 'disabled'}>
                    <canvas class="char-portrait-canvas" data-char-id="${item.id}" width="96" height="96"></canvas>
                </button>
                <div class="inventory-info">
                    <div class="inventory-name">${item.name} <small>${item.nameZh || ''}</small></div>
                    <div class="inventory-desc">${item.tagline}</div>
                    <button class="btn-secondary inventory-action" onclick="selectWardrobeCharacter('${item.id}')" ${ready ? '' : 'disabled'}>
                        ${active ? '使用中' : (ready ? '选择角色' : '资源准备中')}
                    </button>
                </div>
            </div>
        `;
    }).join("");
    requestAnimationFrame(() => characters.forEach(item => drawCharPortraitPreview(item.id)));

    const ownedEquipment = EQUIPMENT_ITEMS.filter(item => hasItem(item.id));
    equipmentGrid.innerHTML = ownedEquipment.length ? ownedEquipment.map(item => {
        const equipped = isEquipped(item.id);
        const iconHtml = item.img
            ? `<img src="${item.img}" alt="${item.name}" class="shop-icon-img inventory-icon-img" onerror="this.style.display='none';this.nextSibling && (this.nextSibling.style.display='');">`
            : '';
        const fallbackIcon = `<span class="shop-icon-emoji" style="${item.img ? 'display:none' : ''}">${item.icon}</span>`;
        return `
            <div class="inventory-card ${equipped ? 'active' : ''}">
                <div class="inventory-icon">${iconHtml}${fallbackIcon}</div>
                <div class="inventory-info">
                    <div class="inventory-name">${item.name}</div>
                    <div class="inventory-desc">${item.desc}</div>
                    <button class="btn-secondary inventory-action" onclick="toggleEquipItem('${item.id}')">${equipped ? '卸下' : '装备'}</button>
                </div>
            </div>
        `;
    }).join("") : `<div class="inventory-empty">还没有装备，去商店看看。</div>`;

    skinGrid.innerHTML = SKIN_ITEMS.map(item => {
        const owned = hasItem(item.id);
        const active = (playerStats.activeSkin || "default") === item.id;
        return `
            <div class="inventory-card skin-card ${active ? 'active' : ''} ${owned ? '' : 'locked'}">
                <button class="skin-preview ${item.id}" onclick="selectWardrobeSkin('${item.id}')" ${owned ? "" : "disabled"}>${renderSkinCoinFace(item)}</button>
                <div class="inventory-info">
                    <div class="inventory-name">${item.name}</div>
                    <div class="inventory-desc">${owned ? item.desc : `商店购买后解锁，价格 ${item.price}`}</div>
                    <button class="btn-secondary inventory-action" ${owned ? `onclick="equipSkin('${item.id}')"` : "disabled"}>${active ? '使用中' : (owned ? '换上' : '未拥有')}</button>
                </div>
            </div>
        `;
    }).join("");
}

function selectWardrobeCharacter(charId) {
    const def = CHARACTER_DEFS[charId];
    if (!def || def.status !== "mvp_ready") return;
    onCharCardClick(charId);
    renderInventory();
}

function handleCharacterUpdated(data) {
    if (!data.username || !data.character_id) return;
    gameState.playerCharacters[data.username] = _resolveCharId(data.character_id);
    if (data.username === currentUser) {
        gameState.selectedCharacter = _resolvePlayableCharacterId(data.character_id);
        playerStats.activeCharacter = gameState.selectedCharacter;
        saveStats();
    }
    if (currentRoom) {
        currentRoom.player_characters = currentRoom.player_characters || {};
        currentRoom.player_characters[data.username] = data.character_id;
        updateRoomSceneAvatars(currentRoom);
    }
    if (gameState.isPlaying) render();
}

function renderCharacterWardrobeShowcase(character) {
    const el = document.getElementById("character-showcase");
    if (!el || !character) return;
    disposeCharacterShowcase();
    el.innerHTML = `
        <div class="skin-stage character-stage">
            <canvas id="character-showcase-canvas" class="character-showcase-canvas" width="220" height="150"></canvas>
        </div>
        <div class="skin-stage-info">
            <div class="skin-stage-name">${character.name} <small>${character.nameZh || ''}</small></div>
            <div class="skin-stage-desc">${character.desc}</div>
            <div class="character-skill-pill">${character.skill.icon} ${character.skill.name}</div>
        </div>
    `;
    drawCharacterShowcase(character.id);
}

async function drawCharacterShowcase(charId) {
    await loadCharacterSprite(charId);
    const canvas = document.getElementById("character-showcase-canvas");
    if (!canvas) return;
    const img = _getSpriteImage(charId);
    const config = _getSpriteConfig(charId);
    if (!img || !config || !config.directions?.S) return;
    startCharacter3DShowcase(canvas, img, config, charId);
}

function disposeCharacterShowcase() {
    characterShowcaseToken++;
    if (characterShowcaseRuntime?.dispose) characterShowcaseRuntime.dispose();
    characterShowcaseRuntime = null;
}

function drawCharacterShowcaseFallback(canvas, img, config) {
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const frameIndex = config.directions.S.idle[0];
    ctx.imageSmoothingEnabled = false;
    const frame = _sanitizeSpriteFrame(config.character_id || "aria", img, config, frameIndex);
    _drawNormalizedSpriteFrame(ctx, frame, canvas.width / 2, canvas.height - 8, 128, { pad: 2 });
}

async function startCharacter3DShowcase(canvas, img, config, charId) {
    const token = ++characterShowcaseToken;
    if (token !== characterShowcaseToken || !canvas.isConnected) return;
    const ctx = canvas.getContext("2d");
    const directions = config.direction_order || ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    const start = performance.now();
    let raf = 0;
    const draw = now => {
        if (token !== characterShowcaseToken || !canvas.isConnected) return;
        const elapsed = now - start;
        const width = canvas.width;
        const height = canvas.height;
        const directionIndex = Math.floor(elapsed / 1400) % directions.length;
        const direction = config.directions[directions[directionIndex]] || config.directions.S;
        const frames = direction.walk?.length ? direction.walk : direction.idle;
        const frameIndex = frames[Math.floor(elapsed / 140) % frames.length];
        const cleanFrame = _sanitizeSpriteFrame(charId, img, config, frameIndex);

        ctx.clearRect(0, 0, width, height);
        ctx.save();
        ctx.fillStyle = "rgba(8, 16, 31, 0.24)";
        ctx.beginPath();
        ctx.ellipse(width * 0.5, height - 18, 44, 10, 0, 0, Math.PI * 2);
        ctx.fill();
        _drawNormalizedSpriteFrame(ctx, cleanFrame, width * 0.5, height - 24, 118, { pad: 2 });
        ctx.restore();
        raf = requestAnimationFrame(draw);
    };
    draw(start);
    characterShowcaseRuntime = {
        characterId: charId,
        dispose() {
            cancelAnimationFrame(raf);
        },
    };
}

function renderSkinCoinFace(item) {
    const mark = item.icon || "●";
    const cls = item.id || "default";
    return `<span class="skin-coin ${cls}"><span class="skin-coin-face">${mark}</span><span class="skin-coin-edge"></span></span>`;
}

function renderSkinShowcase(item) {
    const el = document.getElementById("skin-showcase");
    if (!el || !item) return;
    const owned = hasItem(item.id);
    const active = (playerStats.activeSkin || "default") === item.id;
    el.innerHTML = `
        <div class="skin-stage ${owned ? "" : "locked"}">
            <canvas id="skin-3d-canvas" class="skin-3d-canvas" width="220" height="150"></canvas>
            <div id="skin-3d-fallback" class="skin-3d-fallback">${renderSkinCoinFace(item)}</div>
        </div>
        <div class="skin-stage-info">
            <div class="skin-stage-name">${item.name}</div>
            <div class="skin-stage-desc">${owned ? item.desc : "商店购买后可预览完整细节"}</div>
            <button class="btn-secondary inventory-action" ${owned ? `onclick="equipSkin('${item.id}')"` : "disabled"}>${active ? "使用中" : (owned ? "换上这套" : "未拥有")}</button>
        </div>
    `;
    startSkin3DShowcase(item);
}

function getSkinPalette(id) {
    if (id === "skin_shadow") return { face: "#0f172a", edge: "#2563eb", glow: "#38bdf8", mark: "#7dd3fc" };
    if (id === "skin_starlight") return { face: "#92400e", edge: "#f59e0b", glow: "#fde68a", mark: "#fef3c7" };
    if (id === "skin_ranger") return { face: "#064e3b", edge: "#10b981", glow: "#67e8f9", mark: "#d1fae5" };
    return { face: "#238636", edge: "#58a6ff", glow: "#9be9a8", mark: "#ffffff" };
}

function makeSkinFaceTexture(THREE, item) {
    const palette = getSkinPalette(item.id);
    const canvas = document.createElement("canvas");
    canvas.width = 256;
    canvas.height = 256;
    const c = canvas.getContext("2d");
    const grd = c.createRadialGradient(94, 78, 12, 128, 128, 130);
    grd.addColorStop(0, palette.glow);
    grd.addColorStop(0.5, palette.face);
    grd.addColorStop(1, "#05070c");
    c.fillStyle = grd;
    c.beginPath();
    c.arc(128, 128, 110, 0, Math.PI * 2);
    c.fill();
    c.strokeStyle = palette.edge;
    c.lineWidth = 14;
    c.stroke();
    c.strokeStyle = "rgba(255,255,255,.28)";
    c.lineWidth = 3;
    c.beginPath();
    c.arc(128, 128, 86, 0, Math.PI * 2);
    c.stroke();
    c.fillStyle = palette.mark;
    c.font = "bold 88px Arial";
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText(item.icon || "●", 128, 128);
    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    return texture;
}

async function startSkin3DShowcase(item) {
    const canvas = document.getElementById("skin-3d-canvas");
    const fallback = document.getElementById("skin-3d-fallback");
    if (!canvas) return;
    const token = ++skinShowcaseToken;
    if (skinShowcaseRuntime && skinShowcaseRuntime.dispose) {
        skinShowcaseRuntime.dispose();
    }
    skinShowcaseRuntime = null;

    try {
        const THREE = await import("/static/vendor/three/three.module.min.js");
        if (token !== skinShowcaseToken) return;
        const palette = getSkinPalette(item.id);
        const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(canvas.clientWidth || 220, canvas.clientHeight || 150, false);
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(32, (canvas.clientWidth || 220) / (canvas.clientHeight || 150), 0.1, 100);
        camera.position.set(0, 0.2, 5.2);
        scene.add(new THREE.AmbientLight(0xffffff, 1.4));
        const key = new THREE.PointLight(palette.glow, 2.2, 12);
        key.position.set(2.8, 2.4, 3.6);
        scene.add(key);
        const faceTexture = makeSkinFaceTexture(THREE, item);
        const coin = new THREE.Mesh(
            new THREE.CylinderGeometry(1.28, 1.28, 0.28, 96, 1),
            [
                new THREE.MeshStandardMaterial({ color: palette.edge, metalness: 0.55, roughness: 0.32 }),
                new THREE.MeshStandardMaterial({ map: faceTexture, metalness: 0.25, roughness: 0.28 }),
                new THREE.MeshStandardMaterial({ map: faceTexture, metalness: 0.25, roughness: 0.28 }),
            ]
        );
        coin.rotation.x = Math.PI / 2;
        scene.add(coin);
        const ring = new THREE.Mesh(
            new THREE.TorusGeometry(1.37, 0.035, 16, 96),
            new THREE.MeshStandardMaterial({ color: palette.glow, emissive: palette.glow, emissiveIntensity: 0.55 })
        );
        coin.add(ring);
        if (fallback) fallback.style.display = "none";
        let raf = 0;
        const animate = () => {
            coin.rotation.z += 0.018;
            coin.rotation.y = Math.sin(Date.now() * 0.0014) * 0.28;
            renderer.render(scene, camera);
            raf = requestAnimationFrame(animate);
        };
        animate();
        skinShowcaseRuntime = {
            dispose() {
                cancelAnimationFrame(raf);
                faceTexture.dispose();
                coin.geometry.dispose();
                ring.geometry.dispose();
                coin.material.forEach(m => m.dispose());
                ring.material.dispose();
                renderer.dispose();
            },
        };
    } catch (e) {
        drawFallbackSkin3D(canvas, item);
        if (fallback) fallback.style.display = "none";
    }
}

function drawFallbackSkin3D(canvas, item) {
    const ctx = canvas.getContext("2d");
    const palette = getSkinPalette(item.id);
    let angle = 0;
    const token = skinShowcaseToken;
    const draw = () => {
        if (token !== skinShowcaseToken) return;
        const w = canvas.width;
        const h = canvas.height;
        ctx.clearRect(0, 0, w, h);
        const cx = w / 2;
        const cy = h / 2;
        const scaleX = 0.28 + Math.abs(Math.cos(angle)) * 0.72;
        ctx.save();
        ctx.translate(cx, cy);
        ctx.scale(scaleX, 1);
        const grd = ctx.createRadialGradient(-28, -24, 6, 0, 0, 76);
        grd.addColorStop(0, palette.glow);
        grd.addColorStop(0.55, palette.face);
        grd.addColorStop(1, "#05070c");
        ctx.fillStyle = grd;
        ctx.beginPath();
        ctx.arc(0, 0, 54, 0, Math.PI * 2);
        ctx.fill();
        ctx.lineWidth = 9;
        ctx.strokeStyle = palette.edge;
        ctx.stroke();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "rgba(255,255,255,.32)";
        ctx.beginPath();
        ctx.arc(0, 0, 40, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = palette.mark;
        ctx.font = "bold 44px Arial";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(item.icon || "●", 0, 2);
        ctx.restore();
        angle += 0.035;
        skinShowcaseRuntime = { dispose() { skinShowcaseToken++; } };
        requestAnimationFrame(draw);
    };
    draw();
}

function selectWardrobeSkin(id) {
    selectedWardrobeSkin = id;
    renderInventory();
}

function toggleEquipItem(id) {
    if (!hasItem(id)) return;
    const equipped = getEquippedItems();
    if (equipped.includes(id)) {
        playerStats.equippedItems = equipped.filter(x => x !== id);
        showToast("装备已卸下", "info");
    } else {
        equipped.push(id);
        playerStats.equippedItems = equipped;
        showToast("装备成功", "success");
    }
    if (id === "flashlight") {
        gameState.viewRange = Math.max(settings.viewRange || 3, isEquipped("flashlight") ? 4 : 3);
    }
    saveStats();
    renderInventory();
    renderShop();
    renderBuffStatus();
    if (gameState.isPlaying) render();
}

function equipSkin(id) {
    if (!hasItem(id)) return;
    selectedWardrobeSkin = id;
    playerStats.activeSkin = id;
    saveStats();
    // 联机时通知服务器和其他玩家皮肤变更
    if (socket && currentUser) {
        socket.emit("update_skin", { skin: id });
    }
    renderInventory();
    renderShop();
    render();
    const item = SKIN_ITEMS.find(x => x.id === id);
    showToast(`已换上「${item ? item.name : "默认探险者"}」`, "success");
}

function toggleLoginMusic() {
    const next = !(settings.musicEnabled !== false);
    musicSystem.setEnabled(next);
    syncMusicControls();
    showToast(next ? "音乐已开启" : "音乐已关闭");
}

function toggleMusic() {
    const enabled = document.getElementById("music-enabled").checked;
    musicSystem.setEnabled(enabled);
    syncMusicControls();
}

function syncMusicControls() {
    const musicToggle = document.getElementById("music-enabled");
    if (musicToggle) musicToggle.checked = settings.musicEnabled !== false;
    const presetSelect = document.getElementById("bgm-preset");
    if (presetSelect) presetSelect.value = settings.bgmPreset || "calm";
}

function toggleBgmByHotkey() {
    const next = !(settings.musicEnabled !== false);
    if (next && (settings.bgmPreset || "calm") === "off") {
        settings.bgmPreset = "calm";
        musicSystem.preset = "calm";
    }
    musicSystem.setEnabled(next);
    syncMusicControls();
    showToast(next ? "BGM 已开启" : "BGM 已关闭");
}

function changeBgmPreset() {
    const preset = document.getElementById("bgm-preset").value;
    musicSystem.playPreset(preset);
    syncMusicControls();
    showToast(`BGM：${(BGM_PRESETS[preset] || BGM_PRESETS.calm).name}`);
}

function renderChatEmojiPanel() {
    const panel = document.getElementById("chat-emoji-panel");
    if (!panel) return;
    panel.innerHTML = CHAT_EMOJIS.map(e => `<button class="emoji-chip" onclick="insertChatEmoji('${e}')">${e}</button>`).join("");
}

function renderRoomChatEmojiPanel() {
    const panel = document.getElementById("rv-chat-emoji-panel");
    if (!panel) return;
    panel.innerHTML = CHAT_EMOJIS.map(e => `<button class="emoji-chip" onclick="insertRoomChatEmoji('${e}')">${e}</button>`).join("");
}

function toggleChatEmojis() {
    document.getElementById("chat-emoji-panel").classList.toggle("open");
    // Close room emoji panel if open
    const roomPanel = document.getElementById("rv-chat-emoji-panel");
    if (roomPanel) roomPanel.classList.remove("open");
}

function toggleRoomChatEmojis() {
    const roomPanel = document.getElementById("rv-chat-emoji-panel");
    if (!roomPanel) return;
    roomPanel.classList.toggle("open");
    // Close lobby emoji panel if open
    const lobbyPanel = document.getElementById("chat-emoji-panel");
    if (lobbyPanel) lobbyPanel.classList.remove("open");
}

function insertChatEmoji(emoji) {
    const input = document.getElementById("chat-input");
    input.value += emoji;
    input.focus();
}

function insertRoomChatEmoji(emoji) {
    const input = document.getElementById("rv-chat-input");
    if (!input) return;
    input.value += emoji;
    input.focus();
}

function renderEmoteWheel() {
    const wheel = document.getElementById("emote-wheel");
    if (!wheel) return;
    wheel.innerHTML = GAME_EMOTES.map(e => `
        <div class="emote-choice">${e.icon}<span>${e.key}</span></div>
    `).join("");
}

function showEmoteWheel() {
    const wheel = document.getElementById("emote-wheel");
    if (wheel) wheel.classList.add("open");
}

function hideEmoteWheelSoon() {
    setTimeout(() => {
        if (!qHeld) {
            const wheel = document.getElementById("emote-wheel");
            if (wheel) wheel.classList.remove("open");
        }
    }, 180);
}

function sendGameEmoteByKey(key) {
    const item = GAME_EMOTES.find(e => e.key === key);
    if (!item) return;
    playerEmotes[currentUser] = { icon: item.icon, until: Date.now() + 2600 };
    if (socket && currentRoom) {
        socket.emit("game_emote", { emote: item.icon });
    }
    render();
    qHeld = false;
    hideEmoteWheelSoon();
}

// ── 巨力臂方向选择轮盘 ─────────────────────────────────
let powerArmSelectedDir = null; // {dr, dc}
const POWER_ARM_POS_KEY = "powerArmWheelPos";

const POWER_ARM_DIRS = [
    { dr: -1, dc: 0, icon: "↑", label: "W/上" },
    { dr: 0, dc: -1, icon: "←", label: "A/左" },
    { dr: 0, dc: 1, icon: "→", label: "D/右" },
    { dr: 1, dc: 0, icon: "↓", label: "S/下" },
];

function renderPowerArmWheel() {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const isHammer = _currentWheelMode === "hammer";
    const power = gameState.equipment?.power_arm;
    const isPickup = !power?.carryingWall;

    let title, hint;
    if (isHammer) {
        title = "🔨 破墙锤";
        hint = powerArmSelectedDir
            ? `已选：${getDirLabel(powerArmSelectedDir.dr, powerArmSelectedDir.dc)}　Enter 确认 / Esc 取消`
            : "拖动内圈 / WASD / 方向键选方向 / Enter 确认 / Esc 取消";
    } else {
        title = isPickup ? "🦾 拾取墙块" : "🦾 放置墙块";
        hint = powerArmSelectedDir
            ? `已选：${getDirLabel(powerArmSelectedDir.dr, powerArmSelectedDir.dc)}　Enter 确认 / Esc 取消`
            : "拖动内圈 / WASD / 方向键选方向 / Enter 确认 / Esc 取消";
    }

    wheel.innerHTML = `
        <div class="wheel-header" onmousedown="onWheelDragStart(event)" ontouchstart="onWheelTouchStart(event)" style="touch-action:none;">
            <span class="grip">⠿</span>
            <span class="close-x" onclick="onPowerArmCancel()">✕</span>
        </div>
        <div class="wheel-title">${title}<br><small style="color:#484f58;font-size:.68rem;">${hint}</small></div>
        <div class="wheel-dir">
            <div class="wheel-cell" data-dr="-1" data-dc="0" onclick="onPowerArmDir(-1,0)" title="W/上">↑</div>
        </div>
        <div class="wheel-row">
            <div class="wheel-cell" data-dr="0" data-dc="-1" onclick="onPowerArmDir(0,-1)" title="A/左">←</div>
            <div class="wheel-cell" onclick="onPowerArmConfirm()" title="Enter 确认" style="font-size:.9rem;">✓</div>
            <div class="wheel-cell" data-dr="0" data-dc="1" onclick="onPowerArmDir(0,1)" title="D/右">→</div>
        </div>
        <div class="wheel-dir">
            <div class="wheel-cell" data-dr="1" data-dc="0" onclick="onPowerArmDir(1,0)" title="S/下">↓</div>
        </div>
        <div class="wheel-cancel" onclick="onPowerArmCancel()">取消 (Esc)</div>
    `;

    updatePowerArmWheelSelection();
    document.addEventListener("mousemove", onPowerArmDocMouseMove);
    document.addEventListener("mouseup", onPowerArmDocMouseUp);
    document.addEventListener("touchmove", onPowerArmDocTouchMove, { passive: false });
    document.addEventListener("touchend", onPowerArmDocTouchEnd);
}

// ── 轮盘整体拖动 ─────────────────────────────────────
let _wheelDragging = false;
let _wheelDragOffX = 0, _wheelDragOffY = 0;

function onWheelDragStart(e) {
    e.preventDefault();
    e.stopPropagation();
    // 先标记为"在标题栏按下"，不锁方向检测；真正移动后才锁
    _wheelHoveringHeader = true;
    _wheelDragging = false;
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const rect = wheel.getBoundingClientRect();
    wheel.style.left = rect.left + "px";
    wheel.style.bottom = "auto";
    wheel.style.top = rect.top + "px";
    wheel.style.transform = "none";
    _wheelDragOffX = e.clientX - rect.left;
    _wheelDragOffY = e.clientY - rect.top;
    _dragStartX = e.clientX;
    _dragStartY = e.clientY;
    document.addEventListener("mousemove", onWheelDragMove);
    document.addEventListener("mouseup", onWheelDragEnd);
}

let _dragStartX = 0, _dragStartY = 0;

function onWheelDragMove(e) {
    const dx = e.clientX - _dragStartX;
    const dy = e.clientY - _dragStartY;
    // 移动超过阈值才认定为"拖动轮盘"
    if (_wheelDragging) {
        const wheel = document.getElementById("power-arm-wheel");
        if (!wheel) return;
        const vw = window.innerWidth, vh = window.innerHeight;
        const ww = wheel.offsetWidth, wh = wheel.offsetHeight;
        let nx = e.clientX - _wheelDragOffX;
        let ny = e.clientY - _wheelDragOffY;
        nx = Math.max(0, Math.min(nx, vw - ww));
        ny = Math.max(0, Math.min(ny, vh - wh));
        wheel.style.left = nx + "px";
        wheel.style.top = ny + "px";
    } else if (_wheelHoveringHeader && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
        _wheelDragging = true; // 开始真正拖动，锁方向检测
    }
}

function onWheelDragEnd(e) {
    _wheelDragging = false;
    _wheelHoveringHeader = false;
    document.removeEventListener("mousemove", onWheelDragMove);
    document.removeEventListener("mouseup", onWheelDragEnd);
    // 拖动结束后，如果移动了就不确认方向（拖动是移动轮盘）
    // 如果没移动（原地点击标题栏），也不确认方向（只移动了轮盘）
}

function onWheelTouchStart(e) {
    const touch = e.touches[0];
    if (!touch) return;
    _wheelHoveringHeader = true;
    _wheelDragging = false;
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const rect = wheel.getBoundingClientRect();
    wheel.style.left = rect.left + "px";
    wheel.style.bottom = "auto";
    wheel.style.top = rect.top + "px";
    wheel.style.transform = "none";
    _wheelDragOffX = touch.clientX - rect.left;
    _wheelDragOffY = touch.clientY - rect.top;
    _dragStartX = touch.clientX;
    _dragStartY = touch.clientY;
    document.addEventListener("touchmove", onWheelTouchDragMove, { passive: false });
    document.addEventListener("touchend", onWheelTouchDragEnd);
}

function onWheelTouchDragMove(e) {
    if (!_wheelDragging) {
        const touch = e.touches[0];
        if (!touch) return;
        const dx = touch.clientX - _dragStartX;
        const dy = touch.clientY - _dragStartY;
        if (_wheelHoveringHeader && (Math.abs(dx) > 5 || Math.abs(dy) > 5)) {
            _wheelDragging = true;
        }
    }
    if (_wheelDragging) {
        e.preventDefault();
        const touch = e.touches[0];
        if (!touch) return;
        const wheel = document.getElementById("power-arm-wheel");
        if (!wheel) return;
        const vw = window.innerWidth, vh = window.innerHeight;
        const ww = wheel.offsetWidth, wh = wheel.offsetHeight;
        let nx = touch.clientX - _wheelDragOffX;
        let ny = touch.clientY - _wheelDragOffY;
        nx = Math.max(0, Math.min(nx, vw - ww));
        ny = Math.max(0, Math.min(ny, vh - wh));
        wheel.style.left = nx + "px";
        wheel.style.top = ny + "px";
    }
}

function onWheelTouchDragEnd(e) {
    _wheelDragging = false;
    _wheelHoveringHeader = false;
    document.removeEventListener("touchmove", onWheelTouchDragMove);
    document.removeEventListener("touchend", onWheelTouchDragEnd);
}

function getDirLabel(dr, dc) {
    if (dr === -1 && dc === 0) return "↑ 上";
    if (dr === 1 && dc === 0) return "↓ 下";
    if (dr === 0 && dc === -1) return "← 左";
    if (dr === 0 && dc === 1) return "→ 右";
    return "";
}

function updatePowerArmWheelSelection() {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    wheel.querySelectorAll(".wheel-cell").forEach(cell => {
        const dr = parseInt(cell.dataset.dr || "0");
        const dc = parseInt(cell.dataset.dc || "0");
        if (powerArmSelectedDir && powerArmSelectedDir.dr === dr && powerArmSelectedDir.dc === dc) {
            cell.classList.add("selected");
        } else {
            cell.classList.remove("selected");
        }
    });
}

let _currentWheelMode = "power_arm"; // "power_arm" | "hammer"

function showPowerArmWheel(mode) {
    _currentWheelMode = mode || "power_arm";
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    powerArmSelectedDir = null;
    applyWheelPosition();
    renderPowerArmWheel();
    wheel.classList.add("open");
}

function hidePowerArmWheelSoon() {
    setTimeout(() => {
        const gHeld = document.querySelector("[data-key=g]") ? true : false;
        if (!gHeld) {
            const wheel = document.getElementById("power-arm-wheel");
            if (wheel) wheel.classList.remove("open");
        }
    }, 180);
}

function onPowerArmDir(dr, dc) {
    powerArmSelectedDir = { dr, dc };
    updatePowerArmWheelSelection();
    renderPowerArmWheel();
}

function onPowerArmConfirm() {
    if (!powerArmSelectedDir) {
        showToast("请先选择方向", "info");
        return;
    }
    const dr = powerArmSelectedDir.dr;
    const dc = powerArmSelectedDir.dc;
    cleanupPowerArmListeners();
    saveWheelPosition();
    const wheel = document.getElementById("power-arm-wheel");
    if (wheel) wheel.classList.remove("open");

    if (_currentWheelMode === "hammer") {
        const hammer = gameState.equipment?.hammer;
        if (!isEquipped("hammer") || !hammer || hammer.uses <= 0) {
            showToast("破墙锤没有装备或次数用完了", "error");
            return;
        }
        const ok = applyLocalEquipmentUse({ item: "hammer" }, dr, dc);
        if (!ok) {
            showToast("前方没有可破坏的墙或障碍物", "error");
            return;
        }
        hammer.uses--;
        emitEquipmentUse({ item: "hammer" }, dr, dc);
        soundSystem.playAchievement();
        showToast("破墙锤生效", "success");
        renderBuffStatus();
        render();
    } else {
        handlePowerArmDirection(dr, dc);
    }
    gHeld = false;
}

function onPowerArmCancel() {
    cleanupPowerArmListeners();
    saveWheelPosition();
    const wheel = document.getElementById("power-arm-wheel");
    if (wheel) wheel.classList.remove("open");
    gHeld = false;
    powerArmSelectedDir = null;
    showToast("已取消", "info");
}

function saveWheelPosition() {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const left = wheel.style.left;
    const top = wheel.style.top;
    const bottom = wheel.style.bottom;
    const transform = wheel.style.transform;
    if (left && top) {
        sessionStorage.setItem(POWER_ARM_POS_KEY, JSON.stringify({ left, top, bottom, transform }));
    }
}

function loadWheelPosition() {
    try {
        const raw = sessionStorage.getItem(POWER_ARM_POS_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch { return null; }
}

function applyWheelPosition() {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const pos = loadWheelPosition();
    if (pos) {
        wheel.style.left = pos.left;
        wheel.style.top = pos.top;
        wheel.style.bottom = pos.bottom || "auto";
        wheel.style.transform = pos.transform || "none";
    } else {
        resetWheelPosition();
    }
}

function resetWheelPosition() {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    wheel.style.left = "50%";
    wheel.style.bottom = "24px";
    wheel.style.top = "auto";
    wheel.style.transform = "translateX(-50%)";
}

function cleanupPowerArmListeners() {
    document.removeEventListener("mousemove", onPowerArmDocMouseMove);
    document.removeEventListener("mouseup", onPowerArmDocMouseUp);
    document.removeEventListener("touchmove", onPowerArmDocTouchMove);
    document.removeEventListener("touchend", onPowerArmDocTouchEnd);
    document.removeEventListener("mousemove", onWheelDragMove);
    document.removeEventListener("mouseup", onWheelDragEnd);
    document.removeEventListener("touchmove", onWheelTouchDragMove);
    document.removeEventListener("touchend", onWheelTouchDragEnd);
    _wheelDragging = false;
    _wheelHoveringHeader = false;
    _powerArmDragActive = false;
}

// 鼠标拖动方向（document 级别，轮盘打开时生效）
let _powerArmDragActive = false;
// _wheelHoveringHeader: mousedown 发生在标题栏，尚未确认是拖动还是点按
let _wheelHoveringHeader = false;

function onPowerArmDocMouseMove(e) {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel || !wheel.classList.contains("open")) return;
    if (_wheelDragging || _wheelHoveringHeader) return;
    _powerArmDragActive = true;
    pickDirFromMouse(e);
}

function onPowerArmDocMouseUp(e) {
    if (_wheelDragging) return;
    // 如果是从标题栏松手，不触发方向确认
    if (_wheelHoveringHeader) { _wheelHoveringHeader = false; return; }
    if (_powerArmDragActive && powerArmSelectedDir) {
        onPowerArmConfirm();
    }
    _powerArmDragActive = false;
}

// 触摸方向（document 级别）
function onPowerArmDocTouchMove(e) {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel || !wheel.classList.contains("open")) return;
    if (_wheelDragging || _wheelHoveringHeader) return;
    e.preventDefault();
    pickDirFromTouch(e);
}
function onPowerArmDocTouchEnd(e) {
    if (_wheelDragging) return;
    if (powerArmSelectedDir) {
        onPowerArmConfirm();
    }
}

function pickDirFromMouse(e) {
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const rect = wheel.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const dx = e.clientX - cx;
    const dy = e.clientY - cy;
    pickDirFromDelta(dx, dy);
}

function pickDirFromTouch(e) {
    const touch = e.touches[0];
    if (!touch) return;
    const wheel = document.getElementById("power-arm-wheel");
    if (!wheel) return;
    const rect = wheel.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const dx = touch.clientX - cx;
    const dy = touch.clientY - cy;
    pickDirFromDelta(dx, dy);
}

function pickDirFromDelta(dx, dy) {
    if (Math.abs(dx) < 5 && Math.abs(dy) < 5) return; // too close to center
    if (Math.abs(dx) > Math.abs(dy)) {
        onPowerArmDir(0, dx > 0 ? 1 : -1);
    } else {
        onPowerArmDir(dy > 0 ? 1 : -1, 0);
    }
}

function loadAchievements() {
    try {
        const key = currentUser ? `mazeAchievements:${currentUser}` : "mazeAchievements:guest";
        return JSON.parse(localStorage.getItem(key) || "[]");
    } catch {
        return [];
    }
}

function saveAchievements() {
    const key = currentUser ? `mazeAchievements:${currentUser}` : "mazeAchievements:guest";
    localStorage.setItem(key, JSON.stringify(playerAchievements));
}

function loadStats() {
    try {
        const key = currentUser ? `mazeStats:${currentUser}` : "mazeStats:guest";
        return {
            coins: 60,
            ownedItems: [],
            equippedItems: [],
            activeSkin: "default",
            ...JSON.parse(localStorage.getItem(key) || "{}"),
        };
    } catch {
        return { coins: 60, ownedItems: [], equippedItems: [], activeSkin: "default" };
    }
}

function saveStats() {
    const key = currentUser ? `mazeStats:${currentUser}` : "mazeStats:guest";
    localStorage.setItem(key, JSON.stringify(playerStats));
}

function reloadUserProgress() {
    playerAchievements = loadAchievements();
    playerStats = loadStats();
gameState.selectedCharacter = _resolvePlayableCharacterId(playerStats.activeCharacter || "aria");
    selectedWardrobeSkin = playerStats.activeSkin || "default";
    updateMyAchievements();
    updateWalletUI();
    renderShop();
    renderAchievementsList();
}

function loadSettings() {
    try {
        return JSON.parse(localStorage.getItem("mazeSettings") || "{}");
    } catch {
        return {};
    }
}

function saveSettings() {
    localStorage.setItem("mazeSettings", JSON.stringify(settings));
}

// ══════════════════════════════════════════════════════════════
// 单人快速游戏
// ══════════════════════════════════════════════════════════════

function showSoloModal() {
    document.getElementById("solo-modal").style.display = "flex";
}

function closeSoloModal() {
    document.getElementById("solo-modal").style.display = "none";
}

function onSoloModeChange() {
    const mode = document.getElementById("solo-mode").value;
    document.getElementById("solo-time-row").style.display =
        mode.includes("限时") ? "block" : "none";
}

function doStartSolo() {
    if (!socket || !currentUser) {
        showToast("请先登录", "error");
        return;
    }
    const rows  = parseInt(document.getElementById("solo-rows").value) || 15;
    const cols  = parseInt(document.getElementById("solo-cols").value) || 15;
    const algo  = document.getElementById("solo-algo").value;
    const mode  = document.getElementById("solo-mode").value;
    const tl    = mode.includes("限时") ? parseInt(document.getElementById("solo-time").value) : null;
    const extra = parseInt(document.getElementById("solo-passages").value) || 0;
    const dyn   = document.getElementById("solo-dynamic").value;
    const botCount = parseInt(document.getElementById("solo-bot-count")?.value) || 0;
    const botDifficulty = document.getElementById("solo-bot-difficulty")?.value || "normal";

    closeSoloModal();
    const characterId = _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria");
    gameState.selectedCharacter = characterId;
    playerStats.activeCharacter = characterId;
    saveStats();
    socket.emit("solo_start", {
        rows, cols, algorithm: algo, mode,
        time_limit: tl, extra_passages: extra, dynamic: dyn,
        bot_count: botCount, bot_difficulty: botDifficulty,
        skin: playerStats.activeSkin || "default",  // 发送当前皮肤
        character_id: characterId,
    });
    soundSystem.playJoin();
}

// ══════════════════════════════════════════════════════════════
// 道具收集处理
// ══════════════════════════════════════════════════════════════

function handleItemCollected(data) {
    gameState.items = data.items || gameState.items;

    const item = data.item;
    const isMe = data.username === currentUser;

    if (isMe) {
        soundSystem.playAchievement();
        showToast(`🎁 拾取道具：${item.icon} ${item.desc || item.type}！`, "success");

        if (item.effect === "reveal") {
            // 指南针：显示全图 5 秒
            gameState.compassActive = true;
            showToast("🧭 指南针激活！全图可见 5 秒", "info");
            if (gameState.compassTimer) clearTimeout(gameState.compassTimer);
            gameState.compassTimer = setTimeout(() => {
                gameState.compassActive = false;
                gameState.compassTimer  = null;
                showToast("🧭 指南针效果结束", "info");
            }, 5000);
        } else if (item.effect === "protect") {
            gameState.shieldActive = true;
            showToast("🛡️ 护盾已激活，可抵挡一次碰撞！", "info");
        } else if (item.effect === "time+30") {
            if (gameState.timeLimit) {
                gameState.timeLimit += 30;
                showToast("⏳ 时间+30秒！", "info");
            }
        }
    } else {
        showToast(`${data.username} 拾取了 ${item.icon}`, "info");
    }
    render();
}

function handleShieldUsed(data) {
    if (data.username === currentUser) {
        gameState.shieldActive = false;
        showToast("🛡️ 护盾已消耗，抵挡了一次碰撞！", "info");
    }
}

// ══════════════════════════════════════════════════════════════
// 迷宫保存 / 加载
// ══════════════════════════════════════════════════════════════

function saveMaze() {
    if (!gameState.maze) {
        showToast("当前没有迷宫可保存", "error");
        return;
    }
    const modal = document.getElementById("save-maze-modal");
    const nameInput = document.getElementById("save-maze-name");
    const noteInput = document.getElementById("save-maze-note");
    if (nameInput) {
        const size = `${gameState.maze.rows || "?"}x${gameState.maze.cols || "?"}`;
        nameInput.value = `${getPlayerIcon()}_${size}_${new Date().toLocaleDateString().replace(/[\/\s]+/g, "_")}`;
    }
    if (noteInput) noteInput.value = "";
    if (modal) modal.style.display = "flex";
}

function closeSaveMazeModal() {
    const modal = document.getElementById("save-maze-modal");
    if (modal) modal.style.display = "none";
}

async function confirmSaveMaze() {
    if (!gameState.maze) {
        closeSaveMazeModal();
        showToast("当前没有迷宫可保存", "error");
        return;
    }
    const saveName = (document.getElementById("save-maze-name")?.value || "").trim();
    const note = (document.getElementById("save-maze-note")?.value || "").trim();
    const includeDynamics = document.getElementById("save-maze-dynamics")?.checked !== false;
    try {
        const res = await fetch("/api/save-maze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                maze: gameState.maze,
                name: saveName,
                meta: {
                    note,
                    mode: gameState.mode,
                    rows: gameState.maze.rows,
                    cols: gameState.maze.cols,
                    skin: playerStats.activeSkin || "default",
                },
                items: includeDynamics ? (gameState.items || []) : [],
                obstacles: includeDynamics ? (gameState.obstacles || []) : [],
                timer_walls: includeDynamics ? (gameState.timerWalls || []) : [],
                timer_walls_visible: includeDynamics ? gameState.timerWallsVisible : true,
            }),
        });
        const data = await res.json();
        if (data.ok) {
            closeSaveMazeModal();
            showToast(`💾 已保存：${data.filename}`, "success");
        } else {
            showToast(data.msg, "error");
        }
    } catch (e) {
        // 降级：直接下载 JSON
        const blob = new Blob([JSON.stringify({
            format: "maze-save-v2",
            maze: gameState.maze,
            meta: { note, mode: gameState.mode },
        }, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${saveName || `maze_${Date.now()}`}.json`;
        a.click();
        closeSaveMazeModal();
        showToast("💾 迷宫已下载到本地", "success");
    }
}

async function showLoadMazeModal() {
    const modal = document.getElementById("load-maze-modal");
    modal.style.display = "flex";
    // 获取存档列表
    try {
        const res  = await fetch("/api/list-saves");
        const list = await res.json();
        const ul   = document.getElementById("save-list");
        if (list.length === 0) {
            ul.innerHTML = "<li class='empty'>暂无存档</li>";
        } else {
            ul.innerHTML = list.map(entry => {
                const item = typeof entry === "string" ? { filename: entry } : entry;
                const size = item.rows && item.cols ? `${item.rows}×${item.cols}` : "未知尺寸";
                const mode = item.mode ? `<span class="save-tag">${escapeHtml(item.mode)}</span>` : "";
                const note = item.note ? `<div class="save-note">📝 ${escapeHtml(item.note)}</div>` : "";
                const time = item.saved_at ? formatSaveTime(item.saved_at) : "";
                return `
                    <li class="save-item" onclick="showSaveOptions('${escapeAttr(item.filename)}')">
                        <div class="save-name">📁 ${escapeHtml(item.filename.replace(/\.json$/, ""))}</div>
                        <div class="save-meta">
                            ${size} ${mode}
                            <span class="save-time">${time}</span>
                        </div>
                        ${note}
                    </li>
                `;
            }).join("");
        }
    } catch (e) {
        document.getElementById("save-list").innerHTML = "<li class='empty'>加载失败</li>";
    }
}

function formatSaveTime(isoString) {
    try {
        const date = new Date(isoString);
        const now = new Date();
        const isToday = date.toDateString() === now.toDateString();
        if (isToday) {
            return date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
        }
        return date.toLocaleDateString("zh-CN", { month: "short", day: "numeric" }) + " " +
               date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
    } catch {
        return "";
    }
}

function showSaveOptions(filename) {
    // 提供两种加载方式的选择
    const modal = document.createElement("div");
    modal.className = "modal show";
    modal.innerHTML = `
        <div class="modal-content settings-content" style="max-width:380px;">
            <div class="modal-header">
                <h2>📂 加载存档</h2>
                <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
            </div>
            <div class="modal-body">
                <p style="color:#c9d1d9; margin-bottom:16px;">选择加载方式：</p>
                <div style="display:flex; flex-direction:column; gap:10px;">
                    <button class="btn-primary" style="padding:14px;" onclick="loadSaveAsSolo('${escapeAttr(filename)}'); this.closest('.modal').remove();">
                        🚀 作为单人快玩
                        <div style="font-size:.72rem; color:#8b949e; margin-top:4px;">直接开始，使用存档迷宫</div>
                    </button>
                    <button class="btn-secondary" style="padding:14px;" onclick="loadSaveAsRoom('${escapeAttr(filename)}'); this.closest('.modal').remove();">
                        🏠 创建为房间地图
                        <div style="font-size:.72rem; color:#8b949e; margin-top:4px;">创建房间并使用此地图</div>
                    </button>
                </div>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
}

async function loadSaveAsSolo(filename) {
    closeLoadMazeModal();
    await loadSave(filename);
}

async function loadSaveAsRoom(filename) {
    try {
        const res = await fetch(`/api/load-maze/${encodeURIComponent(filename)}`);
        const data = await res.json();
        if (data.ok) {
            closeLoadMazeModal();
            // 创建房间并使用存档迷宫
            const algo = data.maze.algorithm || "DFS 深度优先搜索";
            const mode = (data.meta && data.meta.mode) || "普通模式";
            const timeLimit = mode.includes("限时") ? 120 : null;
            const rows = data.maze.rows;
            const cols = data.maze.cols;
            const dynamic = (data.obstacles && data.obstacles.length && data.timer_walls && data.timer_walls.length)
                ? "both"
                : ((data.obstacles && data.obstacles.length) ? "obstacle" : ((data.timer_walls && data.timer_walls.length) ? "timer" : "none"));

            socket.emit("create_room", {
                name: `📂 ${filename.replace(/\.json$/, "")}`,
                rows, cols, algorithm: algo, mode,
                time_limit: timeLimit, dynamic,
                maze: data.maze,
                items: data.items || [],
                obstacles: data.obstacles || [],
                timer_walls: data.timer_walls || [],
                timer_walls_visible: data.timer_walls_visible !== false,
                skin: playerStats.activeSkin || "default",
                character_id: _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria"),
            });
            showToast(`已创建房间「${filename.replace(/\.json$/, "")}」`, "success");
        } else {
            showToast(data.msg, "error");
        }
    } catch (e) {
        showToast("加载失败", "error");
    }
}

function closeLoadMazeModal() {
    document.getElementById("load-maze-modal").style.display = "none";
}

function escapeHtml(value) {
    return String(value || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function escapeAttr(value) {
    return escapeHtml(value).replace(/`/g, "&#96;");
}

// 内部使用：从存档开始单人快玩
async function loadSave(filename) {
    try {
        const res  = await fetch(`/api/load-maze/${encodeURIComponent(filename)}`);
        const data = await res.json();
        if (data.ok) {
            closeLoadMazeModal();
            if (!socket || !currentUser) {
                showToast("请先登录", "error");
                return;
            }
            // 以存档迷宫大小开始单人游戏
            socket.emit("solo_start", {
                rows:      data.maze.rows,
                cols:      data.maze.cols,
                algorithm: data.maze.algorithm || "DFS 深度优先搜索",
                mode:      (data.meta && data.meta.mode) || "普通模式",
                maze:      data.maze,
                items:     data.items || [],
                obstacles: data.obstacles || [],
                timer_walls: data.timer_walls || [],
                timer_walls_visible: data.timer_walls_visible !== false,
                dynamic:   (data.obstacles && data.obstacles.length && data.timer_walls && data.timer_walls.length)
                    ? "both"
                    : ((data.obstacles && data.obstacles.length) ? "obstacle" : ((data.timer_walls && data.timer_walls.length) ? "timer" : "none")),
                skin: playerStats.activeSkin || "default",
                character_id: _resolvePlayableCharacterId(gameState.selectedCharacter || playerStats.activeCharacter || "aria"),
            });
            showToast(`📂 已加载：${filename}`, "success");
        } else {
            showToast(data.msg, "error");
        }
    } catch (e) {
        showToast("加载失败", "error");
    }
}

function handleChatMsg(data) {
    const box = document.getElementById("chat-box");
    const time = data.time || new Date().toLocaleTimeString();
    const msg = document.createElement("div");
    msg.className = "chat-message";
    msg.innerHTML = `
        <span class="chat-time">${escapeHtml(time)}</span>
        <span class="chat-user">${escapeHtml(data.user)}:</span>
        <span class="chat-text">${escapeHtml(data.msg)}</span>
    `;
    box.appendChild(msg);
    box.scrollTop = box.scrollHeight;

    // 如果房间视图可见且消息包含emoji，在头像上显示气泡
    const roomView = document.getElementById("room-view");
    if (roomView && roomView.style.display !== "none") {
        const emojiMatch = data.msg.match(/(?:[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F1E0}-\u{1F1FF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}]|✦|✧|★|☆|⚡|✨|🌟|⭐|🪙|🔥|💡|🎉|❤️|💪|👏|👍|😂|😭|😡|😱|🤔|🤝|😎|😀|😊|🙃|😴|🤯|🥳|😇)/u);
        if (emojiMatch) {
            showAvatarBubble(data.user, emojiMatch[0]);
        }
    }
}

function escapeHtml(value) {
    return String(value || "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        "\"": "&quot;",
        "'": "&#39;",
    }[ch]));
}

function sendChat() {
    const input = document.getElementById("chat-input");
    const msg = input.value.trim();

    if (!msg) return;

    socket.emit("chat", {
        room_id: currentRoom ? currentRoom.id : null,
        msg: msg
    });

    input.value = "";
}

document.addEventListener("keypress", (e) => {
    if (e.key === "Enter" && e.target.id === "chat-input") {
        sendChat();
    }
});

function showToast(msg, type = "info") {
    const toast = document.getElementById("toast");
    toast.textContent = msg;
    toast.className = `toast ${type}`;
    toast.style.display = "block";
    toast.style.animation = "none";
    toast.offsetHeight;
    toast.style.animation = "slideIn 0.3s ease-out forwards";

    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toast.style.animation = "slideOut 0.3s ease-in forwards";
        setTimeout(() => toast.style.display = "none", 300);
    }, 3000);
}

// ══════════════════════════════════════════════════════════════
// 房间大视图支持
// ══════════════════════════════════════════════════════════════
function showRoomView(room) {
    document.getElementById("lobby-panel").style.display = "none";
    document.getElementById("room-view").style.display = "flex";
    applyRoomLayoutState();
    updateRoomView(room);
    initStarParticles();
}

function hideRoomView() {
    document.getElementById("room-view").style.display = "none";
    document.getElementById("lobby-panel").style.display = "block";
}

function collapseRoomView() {
    hideRoomView();
}

function returnToLobby() {
    if (socket && currentUser) {
        socket.emit("leave_room_req", {});
    }
    hideRoomView();
    currentRoom = null;
    isHost = false;
}

function updateRoomView(room) {
    if (!room) return;

    // 更新房间名称和状态
    document.getElementById("rv-room-name").textContent = room.name || "房间";
    const statusEl = document.getElementById("rv-room-status");
    statusEl.textContent = room.status || room.game_state || "等待中";
    statusEl.className = room.game_state === "playing" ? "badge-red" : "badge-green";

    // 更新金币计数器
    const coinCount = playerStats.coins || 0;
    const sceneCoinCount = document.getElementById("room-scene-coin-count");
    if (sceneCoinCount) {
        sceneCoinCount.textContent = coinCount;
    }

    // 更新配置信息
    const config = room.config || {};
    const configEl = document.getElementById("rv-config");
    if (configEl) {
        configEl.innerHTML = `
            <div><strong>尺寸：</strong>${config.rows || 15}×${config.cols || 15}</div>
            <div><strong>算法：</strong>${config.algorithm || "DFS 深度优先搜索"}</div>
            <div><strong>模式：</strong>${config.mode || "普通模式"}</div>
            ${config.time_limit ? `<div><strong>时间限制：</strong>${config.time_limit}秒</div>` : ""}
            ${config.extra_passages ? `<div><strong>额外通道：</strong>${config.extra_passages}</div>` : ""}
        `;
    }

    // 更新成员列表
    const players = room.players || [];
    const sceneValues = {
        ".scene-room-name": room.name || "房间",
        ".scene-player-count": `${players.length}/${config.max_players || Math.max(players.length, 1)}`,
        ".scene-mode": config.mode || "普通模式",
        ".scene-status": room.status || room.game_state || "等待中",
    };
    Object.entries(sceneValues).forEach(([selector, value]) => {
        document.querySelectorAll(`#room-view ${selector}`).forEach(el => {
            el.textContent = value;
        });
    });
    const readyPlayers = Array.isArray(room.ready_players) ? room.ready_players : [];
    document.getElementById("room-view")?.classList.toggle(
        "all-ready",
        players.length > 0 && readyPlayers.length === players.length
    );
    updateWaitingMiniStatus();

    document.getElementById("rv-member-count").textContent = `(${players.length})`;
    const playersEl = document.getElementById("rv-players");
    if (playersEl) {
        playersEl.innerHTML = players.map(name => {
            const isMe = name === currentUser;
            const isHost = name === room.host;
            return `<li class="${isHost ? 'is-host' : ''} ${isMe ? 'is-me' : ''}">${name}${isHost ? ' 👑' : ''}${isMe ? ' (你)' : ''}</li>`;
        }).join("");
    }

    // 更新大场景中的头像
    updateRoomSceneAvatars(room);

    // 更新开始按钮可见性
    const isRoomHost = currentUser === room.host;
    document.getElementById("rv-host-controls").style.display = isRoomHost ? "block" : "none";
    document.getElementById("rv-guest-controls").style.display = isRoomHost ? "none" : "block";
}

const roomSceneSpots = [
    { id: "cottage-sofa-a", x: 13, y: 75, mobileX: 13, mobileY: 69, role: "rest" },
    { id: "cottage-sofa-b", x: 24, y: 75, mobileX: 27, mobileY: 72, role: "rest" },
    { id: "plaza-left", x: 38, y: 78, mobileX: 40, mobileY: 76, role: "chat" },
    { id: "plaza-center", x: 49, y: 66, mobileX: 50, mobileY: 64, role: "social" },
    { id: "plaza-right", x: 61, y: 78, mobileX: 61, mobileY: 76, role: "social" },
    { id: "maze-path-a", x: 73, y: 79, mobileX: 73, mobileY: 78, role: "ready" },
    { id: "maze-path-b", x: 84, y: 70, mobileX: 84, mobileY: 68, role: "ready" },
    { id: "cottage-table", x: 29, y: 61, mobileX: 31, mobileY: 57, role: "chat" },
    { id: "plaza-back", x: 56, y: 54, mobileX: 57, mobileY: 52, role: "social" },
    { id: "maze-gate", x: 91, y: 80, mobileX: 91, mobileY: 80, role: "ready" },
];
const roomSceneAssignments = new Map();

function getRoomSceneAssignments(room) {
    const roomKey = room.id || room.name || "room";
    const players = room.players || [];
    let assignments = roomSceneAssignments.get(roomKey);
    if (!assignments) {
        assignments = new Map();
        roomSceneAssignments.set(roomKey, assignments);
    }

    [...assignments.keys()].forEach(name => {
        if (!players.includes(name)) assignments.delete(name);
    });
    const usedSpotIds = new Set(assignments.values());
    players.forEach(name => {
        if (assignments.has(name)) return;
        const freeSpot = roomSceneSpots.find(spot => !usedSpotIds.has(spot.id));
        const fallback = roomSceneSpots[assignments.size % roomSceneSpots.length];
        const selected = freeSpot || fallback;
        assignments.set(name, selected.id);
        usedSpotIds.add(selected.id);
    });
    return assignments;
}

function updateRoomSceneAvatars(room) {
    const container = document.getElementById("rsl-avatars");
    if (!container) return;

    const players = room.players || [];
    const skins = room.player_skins || {};
    const characters = room.player_characters || {};
    const assignments = getRoomSceneAssignments(room);

    container.innerHTML = players.map((name, idx) => {
        const isMe = name === currentUser;
        const isRoomHost = name === room.host;
        const spotId = assignments.get(name);
        const spot = roomSceneSpots.find(item => item.id === spotId) || roomSceneSpots[0];
        const skin = skins[name] || "default";
        const characterId = _resolveCharId(characters[name] || (isMe ? gameState.selectedCharacter : _skinToCharacter(skin)));
        const character = CHARACTER_DEFS[characterId] || CHARACTER_DEFS.aria;
        const synced = room.scene_positions?.[name];
        const saved = roomScenePlayerPositions.get(name);
        const position = synced || saved || { x: spot.x, y: spot.y, direction: "south" };
        roomScenePlayerPositions.set(name, position);
        return `
            <div class="rsl-avatar ${isMe ? 'me is-controllable' : ''} ${isRoomHost ? 'is-host' : ''}"
                 id="rsl-av-${idx}" data-player="${escapeHtml(name)}" data-spot="${spot.id}"
                 data-direction="${position.direction || 'south'}"
                 style="--spot-x:${position.x}%;--spot-y:${position.y}%;--spot-mobile-x:${position.x}%;--spot-mobile-y:${position.y}%;--spot-z:${20 + Math.round(position.y)};--avatar-delay:${-(idx * .47)}s;">
                 <canvas class="rsl-character-sprite" width="96" height="96" data-character="${characterId}" aria-label="${character.name}"></canvas>
                 ${isRoomHost ? '<span class="rsl-host-badge">房主</span>' : ''}
                 <em>${escapeHtml(name)}${isMe ? "（你）" : ""}</em>
                <div class="rsl-avatar-bubble" id="rsl-bubble-${idx}" style="display:none;"></div>
            </div>
        `;
    }).join("");
    prepareRoomSceneSprites();
    updateRoomInteractionHint();
}

let roomSceneSpriteFrame = null;

async function prepareRoomSceneSprites() {
    const canvases = [...document.querySelectorAll(".rsl-character-sprite")];
    const characterIds = [...new Set(canvases.map(canvas => canvas.dataset.character || "aria"))];
    await Promise.all(characterIds.map(id => loadCharacterSprite(id)));
    if (!roomSceneSpriteFrame) roomSceneSpriteFrame = requestAnimationFrame(drawRoomSceneSprites);
}

function normalizeRoomDirection(direction) {
    const normalized = String(direction || "S").toUpperCase();
    const aliases = { NORTH: "N", SOUTH: "S", EAST: "E", WEST: "W" };
    return aliases[normalized] || (['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'].includes(normalized) ? normalized : 'S');
}

function drawRoomSceneSprites(now) {
    roomSceneSpriteFrame = null;
    if (!isRoomSceneActive()) return;
    document.querySelectorAll(".rsl-character-sprite").forEach(canvas => {
        const avatar = canvas.closest(".rsl-avatar");
        const characterId = canvas.dataset.character || "aria";
        const config = _getSpriteConfig(characterId);
        const image = _getSpriteImage(characterId);
        if (!avatar || !config || !image) return;
        const direction = normalizeRoomDirection(avatar.dataset.direction);
        const directionData = config.directions?.[direction] || config.directions?.S;
        if (!directionData) return;
        const moving = avatar.classList.contains("is-walking") && !avatar.dataset.action;
        const frames = moving ? directionData.walk : directionData.idle;
        const fps = moving ? (config.animations?.walk?.fps || 8) : (config.animations?.idle?.fps || 2);
        const frameIndex = frames[Math.floor(now / (1000 / fps)) % frames.length];
        const frameWidth = config.frame.width;
        const frameHeight = config.frame.height;
        const columns = config.sheet.columns;
        const context = canvas.getContext("2d");
        context.clearRect(0, 0, canvas.width, canvas.height);
        context.imageSmoothingEnabled = false;
        context.drawImage(
            image,
            (frameIndex % columns) * frameWidth,
            Math.floor(frameIndex / columns) * frameHeight,
            frameWidth,
            frameHeight,
            0, 0, canvas.width, canvas.height
        );
    });
    roomSceneSpriteFrame = requestAnimationFrame(drawRoomSceneSprites);
}

// ══ 等待房间移动与场景交互 ════════════════════════════════════════════
const roomScenePlayerPositions = new Map();
const ROOM_SCENE_BOUNDS = { minX: 5, maxX: 95, minY: 48, maxY: 90 };
const ROOM_SCENE_INTERACTIONS = [
    { id: "star", x: 50, y: 76, range: 12, label: "收集花园星光", action: () => collectGardenStar() },
    { id: "fountain", x: 50, y: 82, range: 10, label: "触摸许愿喷泉", action: () => roomSceneAmbientInteraction("💧 清凉的水花溅起，愿望已经被花园听见。", "water") },
    { id: "tree", x: 27, y: 64, range: 11, label: "摇一摇星光树", action: () => roomSceneAmbientInteraction("🍃 树叶沙沙作响，落下一小片星光。", "leaf") },
    { id: "sofa", x: 18, y: 76, range: 12, label: "在小屋沙发休息", action: () => roomSceneAmbientInteraction("☕ 休息片刻，出发时会更有精神。", "rest") },
    { id: "gate", x: 84, y: 72, range: 13, label: "查看迷宫入口", action: () => showToast("🚪 房主开始游戏后，入口就会开启。", "info") },
];
let roomSceneMoveTarget = null;
let roomSceneMoveFrame = null;
let roomSceneLastEmit = 0;

function isRoomSceneActive() {
    const view = document.getElementById("room-view");
    return Boolean(currentRoom && view && view.style.display !== "none" && currentRoom.game_state !== "playing");
}

function getMyRoomScenePosition() {
    if (!currentUser) return null;
    let position = roomScenePlayerPositions.get(currentUser);
    if (!position && currentRoom) {
        const assignments = getRoomSceneAssignments(currentRoom);
        const spotId = assignments.get(currentUser);
        const spot = roomSceneSpots.find(item => item.id === spotId) || roomSceneSpots[0];
        position = { x: spot.x, y: spot.y, direction: "south" };
        roomScenePlayerPositions.set(currentUser, position);
    }
    return position;
}

function moveRoomScenePlayer(dx, dy, { emit = true, step = 2.25 } = {}) {
    if (!isRoomSceneActive()) return;
    const current = getMyRoomScenePosition();
    if (!current) return;
    const length = Math.hypot(dx, dy) || 1;
    const direction = _directionFromDelta(dy, dx) || normalizeRoomDirection(current.direction);
    const next = {
        x: Math.max(ROOM_SCENE_BOUNDS.minX, Math.min(ROOM_SCENE_BOUNDS.maxX, current.x + dx / length * step)),
        y: Math.max(ROOM_SCENE_BOUNDS.minY, Math.min(ROOM_SCENE_BOUNDS.maxY, current.y + dy / length * step)),
        direction,
    };
    const myAvatar = [...document.querySelectorAll(".rsl-avatar")].find(el => el.dataset.player === currentUser);
    if (["sit", "ready"].includes(myAvatar?.dataset.action)) applyRoomSceneAction(currentUser, myAvatar.dataset.action, false);
    setRoomSceneAvatarPosition(currentUser, next, true);
    if (emit && socket && Date.now() - roomSceneLastEmit > 70) {
        roomSceneLastEmit = Date.now();
        socket.emit("room_scene_move", next);
    }
}

function setRoomSceneAvatarPosition(username, position, walking = false) {
    const safe = {
        x: Math.max(ROOM_SCENE_BOUNDS.minX, Math.min(ROOM_SCENE_BOUNDS.maxX, Number(position.x) || 50)),
        y: Math.max(ROOM_SCENE_BOUNDS.minY, Math.min(ROOM_SCENE_BOUNDS.maxY, Number(position.y) || 70)),
        direction: normalizeRoomDirection(position.direction),
    };
    roomScenePlayerPositions.set(username, safe);
    const avatar = [...document.querySelectorAll(".rsl-avatar")].find(el => el.dataset.player === username);
    if (avatar) {
        avatar.style.setProperty("--spot-x", `${safe.x}%`);
        avatar.style.setProperty("--spot-y", `${safe.y}%`);
        avatar.style.setProperty("--spot-mobile-x", `${safe.x}%`);
        avatar.style.setProperty("--spot-mobile-y", `${safe.y}%`);
        avatar.style.setProperty("--spot-z", 20 + Math.round(safe.y));
        avatar.dataset.direction = safe.direction;
        avatar.classList.toggle("is-walking", walking);
        clearTimeout(avatar._walkTimer);
        avatar._walkTimer = setTimeout(() => avatar.classList.remove("is-walking"), 150);
    }
    if (username === currentUser) updateRoomInteractionHint();
}

function handleRoomScenePosition(data) {
    if (!data?.username || !data.position) return;
    setRoomSceneAvatarPosition(data.username, data.position, true);
}

const ROOM_SCENE_ACTIONS = new Set(["wave", "sit", "cheer", "gather", "ready"]);

function triggerRoomSceneAction(action) {
    if (!isRoomSceneActive() || !ROOM_SCENE_ACTIONS.has(action)) return;
    const avatar = [...document.querySelectorAll(".rsl-avatar")].find(el => el.dataset.player === currentUser);
    const persistent = action === "sit" || action === "ready";
    const active = persistent ? avatar?.dataset.action !== action : true;
    applyRoomSceneAction(currentUser, action, active);
    socket?.emit("room_scene_action", { action, active });
}

function handleRoomSceneAction(data) {
    if (!data?.username || !ROOM_SCENE_ACTIONS.has(data.action)) return;
    if (data.username === currentUser) return; // 本地已即时播放，避免服务器回声重复触发
    applyRoomSceneAction(data.username, data.action, data.active !== false);
}

function applyRoomSceneAction(username, action, active = true) {
    const avatar = [...document.querySelectorAll(".rsl-avatar")].find(el => el.dataset.player === username);
    if (!avatar) return;
    clearTimeout(avatar._actionTimer);
    avatar.classList.remove("action-wave", "action-sit", "action-cheer", "action-gather", "action-ready");
    delete avatar.dataset.action;
    if (!active) return;
    avatar.dataset.action = action;
    avatar.classList.add(`action-${action}`);
    const actionEmoji = { wave: "👋", sit: "🪑", cheer: "🎉", gather: "✨", ready: "🗺️" }[action];
    if (actionEmoji) showAvatarBubble(username, actionEmoji);
    if (username === currentUser && action === "cheer") createParticleBurst("star");
    if (username === currentUser && action === "gather") {
        const nearby = getNearbyRoomInteraction();
        if (nearby?.id === "star") collectGardenStar();
        else createParticleBurst("star");
    }
    if (action !== "sit" && action !== "ready") {
        avatar._actionTimer = setTimeout(() => {
            avatar.classList.remove(`action-${action}`);
            delete avatar.dataset.action;
        }, action === "cheer" ? 1100 : 850);
    }
}

function getNearbyRoomInteraction() {
    const position = getMyRoomScenePosition();
    if (!position) return null;
    return ROOM_SCENE_INTERACTIONS
        .map(item => ({ ...item, distance: Math.hypot(position.x - item.x, position.y - item.y) }))
        .filter(item => item.distance <= item.range)
        .sort((a, b) => a.distance - b.distance)[0] || null;
}

function updateRoomInteractionHint() {
    const hint = document.getElementById("room-interaction-hint");
    if (!hint) return;
    const nearby = getNearbyRoomInteraction();
    hint.classList.toggle("is-ready", Boolean(nearby));
    hint.dataset.interaction = nearby?.id || "";
    const text = hint.querySelector("span");
    if (text) text.textContent = nearby ? nearby.label : "靠近发光物件可互动";
}

function interactWithRoomScene() {
    const nearby = getNearbyRoomInteraction();
    if (!nearby) {
        showToast("再靠近一点，发光的物件都可以互动", "info");
        return;
    }
    nearby.action();
}

function roomSceneAmbientInteraction(message, effect) {
    const scene = document.getElementById("room-scene-large");
    if (scene) {
        scene.dataset.ambientEffect = effect;
        scene.classList.remove("ambient-interaction");
        void scene.offsetWidth;
        scene.classList.add("ambient-interaction");
        setTimeout(() => {
            scene.classList.remove("ambient-interaction");
            delete scene.dataset.ambientEffect;
        }, 900);
    }
    createParticleBurst(effect);
    showToast(message, "success");
}

function startRoomSceneClickMove(x, y) {
    roomSceneMoveTarget = {
        x: Math.max(ROOM_SCENE_BOUNDS.minX, Math.min(ROOM_SCENE_BOUNDS.maxX, x)),
        y: Math.max(ROOM_SCENE_BOUNDS.minY, Math.min(ROOM_SCENE_BOUNDS.maxY, y)),
    };
    cancelAnimationFrame(roomSceneMoveFrame);
    const tick = () => {
        const current = getMyRoomScenePosition();
        if (!current || !roomSceneMoveTarget) return;
        const dx = roomSceneMoveTarget.x - current.x;
        const dy = roomSceneMoveTarget.y - current.y;
        if (Math.hypot(dx, dy) < 2.4) {
            roomSceneMoveTarget = null;
            return;
        }
        moveRoomScenePlayer(dx, dy);
        roomSceneMoveFrame = requestAnimationFrame(tick);
    };
    roomSceneMoveFrame = requestAnimationFrame(tick);
}

const roomSceneHeldKeys = new Set();
let roomSceneKeyboardFrame = null;
let roomSceneKeyboardTick = 0;

function runRoomSceneKeyboardMovement(now) {
    roomSceneKeyboardFrame = null;
    if (!isRoomSceneActive() || roomSceneHeldKeys.size === 0) return;
    const left = roomSceneHeldKeys.has("a") || roomSceneHeldKeys.has("arrowleft");
    const right = roomSceneHeldKeys.has("d") || roomSceneHeldKeys.has("arrowright");
    const up = roomSceneHeldKeys.has("w") || roomSceneHeldKeys.has("arrowup");
    const down = roomSceneHeldKeys.has("s") || roomSceneHeldKeys.has("arrowdown");
    const dx = Number(right) - Number(left);
    const dy = Number(down) - Number(up);
    if ((dx || dy) && now - roomSceneKeyboardTick >= 55) {
        roomSceneKeyboardTick = now;
        moveRoomScenePlayer(dx, dy, { step: 1.25 });
    }
    roomSceneKeyboardFrame = requestAnimationFrame(runRoomSceneKeyboardMovement);
}

document.addEventListener("keydown", event => {
    if (!isRoomSceneActive() || event.target.closest("input, textarea, select, button")) return;
    const key = event.key.toLowerCase();
    const movementKeys = new Set(["w", "arrowup", "s", "arrowdown", "a", "arrowleft", "d", "arrowright"]);
    if (movementKeys.has(key)) {
        event.preventDefault();
        roomSceneMoveTarget = null;
        cancelAnimationFrame(roomSceneMoveFrame);
        roomSceneHeldKeys.add(key);
        if (!roomSceneKeyboardFrame) roomSceneKeyboardFrame = requestAnimationFrame(runRoomSceneKeyboardMovement);
    } else if (key === "e" || key === "enter") {
        event.preventDefault();
        interactWithRoomScene();
    } else if (["1", "2", "3", "4", "5", "6"].includes(key)) {
        event.preventDefault();
        if (key === "6") toggleRoomChatEmojis();
        else triggerRoomSceneAction({ "1": "wave", "2": "sit", "3": "cheer", "4": "gather", "5": "ready" }[key]);
    }
});

document.addEventListener("keyup", event => {
    roomSceneHeldKeys.delete(event.key.toLowerCase());
});

window.addEventListener("blur", () => roomSceneHeldKeys.clear());

function getSkinIcon(skinId) {
    const skinIcons = {
        "default": "●",
        "skin_shadow": "◈",
        "skin_starlight": "✦",
        "skin_ranger": "◆"
    };
    return skinIcons[skinId] || "●";
}

function getSkinStyle(skinId) {
    const skinStyles = {
        "skin_shadow": "background: linear-gradient(135deg, #111827, #2563eb);",
        "skin_starlight": "background: linear-gradient(135deg, #7c2d12, #fbbf24);",
        "skin_ranger": "background: linear-gradient(135deg, #064e3b, #22d3ee);"
    };
    return skinStyles[skinId] || "";
}

// ══ 等待房间星光粒子 ═══════════════════════════════════════════════════
const STAR_POOL_SIZE = 12;
let _starPool = [];
let _starAnimFrame = null;
let gardenStarPending = false;
let gardenStarStatusTimer = null;

function initStarParticles() {
    const container = document.getElementById("rsl-stars");
    if (!container || document.hidden) return;
    container.innerHTML = "";
    _starPool = [];
    const particleCount = window.matchMedia("(max-width: 520px)").matches ? 5 : STAR_POOL_SIZE;
    for (let i = 0; i < particleCount; i++) {
        const el = document.createElement("div");
        el.className = "rsl-star";
        el.textContent = "✦";
        el.style.left = (5 + Math.random() * 90) + "%";
        el.style.top  = (60 + Math.random() * 35) + "%";
        el.style.animationDuration = (6 + Math.random() * 5) + "s";
        el.style.animationDelay    = -(Math.random() * 8) + "s";
        container.appendChild(el);
        _starPool.push(el);
    }
}

function burstStars() {
    _starPool.forEach(el => {
        const angle = Math.random() * Math.PI * 2;
        const dist  = 40 + Math.random() * 60;
        el.style.setProperty("--bx", (Math.cos(angle) * dist) + "px");
        el.style.setProperty("--by", (Math.sin(angle) * dist) + "px");
        el.classList.add("burst");
        setTimeout(() => {
            el.classList.remove("burst");
            el.style.left = (5 + Math.random() * 90) + "%";
            el.style.top  = (60 + Math.random() * 35) + "%";
        }, 500);
    });

    // 额外创建粒子爆炸效果
    createParticleBurst();
}

// ══ 粒子爆炸效果 ══════════════════════════════════════════════════
function createParticleBurst(kind = "star") {
    const scene = [document.getElementById("room-scene-large"), document.getElementById("waiting-room-scene")]
        .find(element => element && element.getBoundingClientRect().width > 0);
    if (!scene) return;

    const rect = scene.getBoundingClientRect();
    const position = getMyRoomScenePosition?.();
    const centerX = position ? rect.width * position.x / 100 : rect.width * 0.5;
    const centerY = position ? rect.height * position.y / 100 : rect.height * 0.72;

    // 使用 Kenney Particle Pack 透明 PNG 创建星形爆裂
    for (let i = 0; i < 12; i++) {
        const particle = document.createElement("div");
        particle.className = `kenney-particle particle-burst particle-${kind} particle-variant-${i % 3}`;
        particle.style.left = centerX + "px";
        particle.style.top = centerY + "px";
        particle.style.setProperty("--particle-size", (18 + Math.random() * 18) + "px");

        const angle = (Math.PI * 2 / 12) * i + Math.random() * 0.5;
        const dist = 50 + Math.random() * 80;
        particle.style.setProperty("--bx", (Math.cos(angle) * dist) + "px");
        particle.style.setProperty("--by", (Math.sin(angle) * dist) + "px");

        scene.appendChild(particle);
        setTimeout(() => particle.remove(), 600);
    }

    // 创建金色光斑粒子
    for (let i = 0; i < 8; i++) {
        const sparkle = document.createElement("div");
        sparkle.className = "particle-sparkle";
        sparkle.style.left = centerX + "px";
        sparkle.style.top = centerY + "px";

        const angle = Math.random() * Math.PI * 2;
        const dist = 30 + Math.random() * 50;
        sparkle.style.setProperty("--bx", (Math.cos(angle) * dist) + "px");
        sparkle.style.setProperty("--by", (Math.sin(angle) * dist) + "px");
        sparkle.style.animationDelay = (i * 0.05) + "s";

        scene.appendChild(sparkle);
        setTimeout(() => sparkle.remove(), 800);
    }
}

// ══ 场景点击收集星光 ══════════════════════════════════════════════════
function onRoomSceneClick(e) {
    // 忽略按钮等交互元素的点击
    if (e.target.closest("button")) return;

    const scene = document.getElementById("room-scene-large");
    if (!scene) return;
    const rect = scene.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    startRoomSceneClickMove(x / rect.width * 100, y / rect.height * 100);

    // 先放视觉星光（纯装饰，金币由服务器验证后发放）
    const star = document.createElement("div");
    star.className = "rsl-star burst";
    star.textContent = "✨";
    star.style.left = (x / rect.width * 100) + "%";
    star.style.top  = (y / rect.height * 100) + "%";
    star.style.setProperty("--bx", (Math.random() * 80 - 40) + "px");
    star.style.setProperty("--by", (Math.random() * -60 - 20) + "px");
    scene.appendChild(star);
    setTimeout(() => star.remove(), 500);
}

function collectGardenStar(event) {
    event?.stopPropagation();
    if (gardenStarPending) return;
    if (playWaitingMiniGame()) {
        gardenStarPending = true;
        updateWaitingMiniStatus();
    }
}

document.addEventListener("visibilitychange", () => {
    const roomView = document.getElementById("room-view");
    roomView?.classList.toggle("scene-paused", document.hidden);
    if (!document.hidden && roomView?.style.display !== "none" && _starPool.length === 0) {
        initStarParticles();
    }
});

// ══ 表情气泡（聊天气泡显示在头像上方）═════════════════════════════════
// 气泡池：缓存正在显示的气泡，超时自动清除
const _bubbleTimers = {};

function showAvatarBubble(playerName, emoji) {
    if (!currentRoom) return;
    const players = currentRoom.players || [];
    const idx = players.indexOf(playerName);
    if (idx < 0) return;

    const bubble = document.getElementById(`rsl-bubble-${idx}`);
    if (!bubble) return;

    // 清除上一个气泡计时器
    if (_bubbleTimers[idx]) {
        clearTimeout(_bubbleTimers[idx]);
        delete _bubbleTimers[idx];
    }

    bubble.textContent = emoji;
    bubble.style.display = "block";

    _bubbleTimers[idx] = setTimeout(() => {
        bubble.style.display = "none";
        delete _bubbleTimers[idx];
    }, 5000);
}

function sendRoomChat() {
    const input = document.getElementById("rv-chat-input");
    const msg = input.value.trim();
    if (!msg) return;

    socket.emit("chat", {
        room_id: currentRoom ? currentRoom.id : null,
        msg: msg
    });
    input.value = "";
}

// 处理房间大视图中的聊天消息
function handleRoomChatMsg(data) {
    // 同时更新大厅侧边栏和房间视图的聊天
    handleChatMsg(data);

    // 如果房间视图可见，也更新它
    const roomView = document.getElementById("room-view");
    if (roomView && roomView.style.display !== "none") {
        const rvChatBox = document.getElementById("rv-chat-box");
        if (rvChatBox) {
            const time = data.time || new Date().toLocaleTimeString();
            const msg = document.createElement("div");
            msg.className = "chat-message";
            msg.innerHTML = `
                <span class="chat-time">${escapeHtml(time)}</span>
                <span class="chat-user ${data.user === currentUser ? 'is-me' : ''}">${escapeHtml(data.user)}:</span>
                <span class="chat-text">${escapeHtml(data.msg)}</span>
            `;
            rvChatBox.appendChild(msg);
            rvChatBox.scrollTop = rvChatBox.scrollHeight;
        }
    }
}

// 角色精灵最后已知方向（用于其他玩家）
const _playerDirections = {};

function _skinToCharacter(skinId) {
    return _resolveCharId(skinId || gameState.selectedCharacter || "aria");
}

init();
