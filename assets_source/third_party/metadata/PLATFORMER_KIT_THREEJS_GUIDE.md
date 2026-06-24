# Kenney Platformer Kit - Three.js 使用指南

## 📊 文件概览

**已下载：** `kenney_platformer-kit.zip` (4.64 MB)
**解压后：** 777 个文件
**许可证：** CC0 1.0（完全免费商用，无需署名）
**适用：** Three.js / Babylon.js / 任何 WebGL 框架

---

## 🎯 纪念碑谷风格适配

### 为什么适合纪念碑谷风格？

1. **几何形状** - 干净的方块、斜坡、曲线
2. **低多边形** - 适合等距视角渲染
3. **模块化** - 可组合成复杂结构
4. **悬挑结构** - `Grass Block Corner` / `Curve` 适合视觉错觉效果
5. **移动平台** - `Moving Block` 系列适合纪念碑谷的"移动路径"机制

---

## 📂 关键文件目录

### 1️⃣ **Grass Blocks**（⭐⭐⭐⭐⭐ 强烈推荐）
**路径：** `PNG/Grass Block/`
**文件：** 20+ 个 PNG 序列（已渲染好的视角）

**适用：**
- 迷宫地面
- 几何路径
- 平台跳跃模块

**Three.js 使用方式：**
```javascript
// 方式 A：直接用 PNG 作为纹理
const textureLoader = new THREE.TextureLoader();
const grassTexture = textureLoader.load('Grass Block/Grass Block.png');

const groundMaterial = new THREE.MeshPhongMaterial({
  map: grassTexture,
  flatShading: true
});

// 方式 B：用 FBX 模型（推荐）
const loader = new THREE.FBXLoader();
loader.load('FBX/Grass Block/Grass Block.fbx', (object) => {
  object.traverse((child) => {
    if (child.isMesh) {
      child.material.flatShading = true;
      child.castShadow = true;
      child.receiveShadow = true;
    }
  });
  scene.add(object);
});
```

---

### 2️⃣ **Moving Blocks**（移动平台）
**路径：** `PNG/Moving Block/`
**文件：** `Moving Block.png`, `Moving Block Large.png`

**适用：**
- 纪念碑谷的"移动路径"机制
- 玩家可站立的移动平台
- 谜题元素（时序移动）

**Three.js 动画示例：**
```javascript
// 移动平台动画
function createMovingPlatform() {
  const loader = new THREE.FBXLoader();
  loader.load('FBX/Moving Block/Moving Block.fbx', (platform) => {
    platform.position.set(-5, 0, 0);
    scene.add(platform);
    
    // 来回移动动画
    function animatePlatform() {
      const time = Date.now() * 0.001;
      platform.position.x = Math.sin(time) * 5;
      requestAnimationFrame(animatePlatform);
    }
    animatePlatform();
  });
}
```

---

### 3️⃣ **Snow Blocks**（雪地方块）
**路径：** `PNG/Snow Block/`
**文件：** 20+ 个 PNG 序列

**适用：**
- 冬季主题迷宫
- 冰面滑动物理
- 蓝色调场景

---

### 4️⃣ **角色模型**（带动画）
**路径：** `FBX/Character/`
**角色：** `character-oobi`, `character-oodi`, `character-ooli`, `character-opi`, `character-oozi`
**动画：** 18 个（idle, walk, run, jump, fall, climb 等）

**Three.js 加载带动画的角色：**
```javascript
const loader = new THREE.FBXLoader();

// 加载 idle 动画
loader.load('FBX/Character/character-oobi/Idle.fbx', (idleAnim) => {
  const mixer = new THREE.AnimationMixer(idleAnim);
  const action = mixer.clipAction(idleAnim.animations[0]);
  action.play();
  
  function updateAnim() {
    mixer.update(0.016); // 60 FPS
    requestAnimationFrame(updateAnim);
  }
  updateAnim();
});
```

---

## 🛠️ Three.js 完整工作流程

### 步骤 1：将 FBX 转为 GLTF（推荐）

FBX 是专有格式，GLTF 是 Web 最佳格式。

**使用 Blender 转换：**
1. 下载 [Blender](https://www.blender.org/download/)
2. 打开 Blender → File → Import → FBX (.fbx)
3. 选择 `FBX/Grass Block/Grass Block.fbx`
4. File → Export → glTF 2.0 (.glb)
5. 保存为 `grass_block.glb`

**批量转换脚本（Blender Python）：**
```python
import bpy
import os

input_dir = "/path/to/FBX/"
output_dir = "/path/to/GLB/"

for file in os.listdir(input_dir):
    if file.endswith(".fbx"):
        # 导入 FBX
        bpy.ops.import_scene.fbx(filepath=os.path.join(input_dir, file))
        
        # 导出 GLB
        output_file = os.path.join(output_dir, file.replace(".fbx", ".glb"))
        bpy.ops.export_scene.gltf(filepath=output_file, export_format='GLB')
        
        # 清空场景
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()
```

---

### 步骤 2：在 Three.js 中加载 GLTF

**使用 GLTFLoader（Three.js 官方）：**
```javascript
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const loader = new GLTFLoader();

loader.load(
  'models/grass_block.glb',
  (gltf) => {
    const model = gltf.scene;
    
    // 启用阴影
    model.traverse((child) => {
      if (child.isMesh) {
        child.castShadow = true;
        child.receiveShadow = true;
        child.material.flatShading = true; // 低多边形风格
      }
    });
    
    scene.add(model);
  },
  (progress) => {
    console.log(`${(progress.loaded / progress.total * 100)}% loaded`);
  },
  (error) => {
    console.error('Error loading model:', error);
  }
);
```

---

### 步骤 3：实现纪念碑谷风格渲染

**1. 等距相机设置**
```javascript
const camera = new THREE.OrthographicCamera(
  -10, 10, 10, -10, 0.1, 1000
);

// 纪念碑谷经典角度
camera.position.set(10, 10, 10);
camera.lookAt(0, 0, 0);
```

**2. 柔和配色（粉紫色调）**
```javascript
const pastelPalette = {
  pink: 0xF5C5C5,
  blue: 0xC5E1F5,
  yellow: 0xF5F5C5,
  green: 0xC5F5E1,
  purple: 0xE1C5F5
};

const material = new THREE.MeshPhongMaterial({
  color: pastelPalette.pink,
  flatShading: true, // 低多边形风格
  shininess: 30
});
```

**3. 柔和光照（模拟日落）**
```javascript
// 主光（暖色）
const mainLight = new THREE.DirectionalLight(0xFFD4A8, 0.8);
mainLight.position.set(10, 20, 10);
mainLight.castShadow = true;
scene.add(mainLight);

// 补光（冷色）
const fillLight = new THREE.DirectionalLight(0xB8D4FF, 0.3);
fillLight.position.set(-10, 10, -10);
scene.add(fillLight);

// 环境光
const ambientLight = new THREE.AmbientLight(0xFFF5E6, 0.6);
scene.add(ambientLight);
```

---

## 🎨 纪念碑谷风格场景构建示例

```javascript
function buildMonumentValleyScene() {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xF5E6FF); // 淡紫色背景
  
  // 1. 创建几何路径
  for (let i = 0; i < 10; i++) {
    loader.load(`models/grass_block_${i}.glb`, (gltf) => {
      gltf.scene.position.set(i * 1.5, 0, 0);
      scene.add(gltf.scene);
    });
  }
  
  // 2. 添加悬挑结构（视觉错觉）
  loader.load('models/grass_block_corner.glb', (gltf) => {
    gltf.scene.position.set(5, 2, 0);
    scene.add(gltf.scene);
  });
  
  // 3. 添加移动平台
  const platform = new THREE.Group();
  loader.load('models/moving_block.glb', (gltf) => {
    platform.add(gltf.scene);
    scene.add(platform);
    
    // 动画：来回移动
    function animate() {
      const time = Date.now() * 0.001;
      platform.position.x = Math.sin(time) * 3;
      requestAnimationFrame(animate);
    }
    animate();
  });
  
  return scene;
}
```

---

## 📦 推荐下载清单

### 核心包（纪念碑谷必备）
1. ✅ **Kenney Platformer Kit**（已下载）
   - Grass Blocks（几何路径）
   - Moving Blocks（移动平台）
   - 角色模型（带动画）

### 扩展包（推荐下载）
2. ⏳ **Quaternius Ultimate Platformer Pack**
   - 21 个 GLTF 模型（直接可用）
   - 下载：https://poly.pizza/bundle/Ultimate-Platformer-Pack-cVxJUWO3nC

3. ⏳ **Quaternius Modular Platforming Bundle**
   - 23 个模块化模型
   - 下载：https://poly.pizza/bundle/Modular-Platforming-Bundle-...

4. ⏳ **Kenney 3D Low Poly Pack**
   - 更多低多边形建筑模块
   - 下载：https://kenney.nl/assets/3d-pack

---

## 🚀 下一步操作

### 选项 A：手动转换 FBX → GLTF（推荐）
1. 下载 Blender：https://www.blender.org/download/
2. 打开 Platformer Kit 的 FBX 文件
3. 导出为 GLB（二进制 GLTF）
4. 在 Three.js 中加载 GLB

### 选项 B：直接使用 PNG（快速原型）
1. 使用 `PNG/` 目录中的已渲染图片
2. 作为纹理应用到简单几何体
3. 快速测试纪念碑谷风格渲染

### 选项 C：使用 OBJ + MTL（中等难度）
1. 使用 `OBJ/` 目录中的模型
2. Three.js `OBJLoader` 加载 OBJ + MTL
3. 不需要 Blender 转换

---

## 📝 示例代码

完整示例代码已生成：
- **文件：** `assets_source/third_party/examples/monument_valley_style_demo.html`
- **功能：**
  - 等距相机
  - 柔和配色
  - 几何方块构建
  - 悬挑结构示例
  - 玩家角色控制

**打开方式：**
```bash
# 直接用浏览器打开
open "assets_source/third_party/examples/monument_valley_style_demo.html"

# 或启动本地服务器
python3 -m http.server 8000
# 然后访问：http://localhost:8000/assets_source/third_party/examples/monument_valley_style_demo.html
```

---

## ❓ 常见问题

### Q1：FBX 文件在 Three.js 中加载失败？
**A：** FBX 是专有格式，推荐转为 GLTF。或使用 `THREE.FBXLoader`（需要额外引入）。

### Q2：模型颜色不对？
**A：** 检查 MTL 文件是否正确加载。或手动设置 `flatShading: true`。

### Q3：性能优化？
**A：**
- 使用 `THREE.InstancedMesh` 复制相同模型
- 合并几何体（`THREE.BufferGeometryUtils.mergeBufferGeometries`）
- 使用纹理图集（Texture Atlas）

---

## 📞 需要帮助？

告诉我你需要：
1. 🎨 **自定义配色方案**（纪念碑谷风格粉紫色调）
2. 🎬 **动画系统**（移动平台、角色动画）
3. 🧩 **谜题机制**（视觉错觉、路径旋转）
4. 📦 **模型优化**（减面、合并、InstancedMesh）

我会为你生成完整的 Three.js 代码！ 🔧
