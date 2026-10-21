import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";

/* ---------------- 基础场景 ---------------- */
const canvas = document.getElementById("scene");
const viewport = document.getElementById("viewport");

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf5f7fa);

const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 200);
camera.position.set(0.6, 1.35, 2.6);

const controls = new OrbitControls(camera, canvas);
controls.target.set(0, 1.15, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxDistance = 12;
controls.minDistance = 0.3;

/* ---------------- 灯光 ---------------- */
const hemi = new THREE.HemisphereLight(0xffffff, 0xd8dee9, 1.6);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(2.5, 4, 3);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.near = 0.5;
keyLight.shadow.camera.far = 15;
keyLight.shadow.camera.left = -2;
keyLight.shadow.camera.right = 2;
keyLight.shadow.camera.top = 3;
keyLight.shadow.camera.bottom = -0.5;
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const fillLight = new THREE.DirectionalLight(0xdfe8ff, 0.7);
fillLight.position.set(-3, 2, 1.5);
scene.add(fillLight);

const rimLight = new THREE.DirectionalLight(0xffffff, 0.9);
rimLight.position.set(-1, 2.5, -3);
scene.add(rimLight);

/* ---------------- 地面 ---------------- */
const ground = new THREE.Mesh(
  new THREE.CircleGeometry(6, 64),
  new THREE.ShadowMaterial({ opacity: 0.12 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

/* ---------------- 状态 ---------------- */
const state = {
  model: null,
  mixer: null,
  actions: {},
  currentAction: null,
  skeletonHelper: null,
  wireframe: false,
  autoRotate: false,
  bgIndex: 0,
  morphTargets: null,   // { mesh, name }
  morphBaseValues: [],
};

const BGS = [
  { color: 0xf5f7fa, name: "浅灰" },
  { color: 0x1f2937, name: "深灰" },
  { color: 0xdbeafe, name: "淡蓝" },
  { color: 0xfdeee9, name: "暖白" },
];

/* ---------------- 模型加载 ---------------- */
// 默认加载已缝合动画的模型；可用 ?model=xxx.glb 覆盖（相对 BASE_URL）
const MODEL_URL =
  import.meta.env.BASE_URL +
  (new URLSearchParams(location.search).get("model") || "model/DunDun_animated.glb");

const loader = new GLTFLoader();
const draco = new DRACOLoader();
draco.setDecoderPath("https://www.gstatic.com/draco/versioned/decoders/1.5.7/");
loader.setDRACOLoader(draco);

setStatus("loading", "正在加载模型…");

loader.load(
  MODEL_URL,
  (gltf) => {
    const model = gltf.scene;
    state.model = model;

    // 自动居中和缩放到合适大小
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const maxDim = Math.max(size.x, size.y, size.z);
    const scale = 1.6 / maxDim;
    model.scale.setScalar(scale);
    model.position.sub(center.multiplyScalar(scale));
    model.position.y += (size.y * scale) / 2;

    model.traverse((o) => {
      if (o.isMesh || o.isSkinnedMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
        o.frustumCulled = false;
        if (o.material) {
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          mats.forEach((m) => {
            m.side = THREE.FrontSide;
            if (m.map) m.map.colorSpace = THREE.SRGBColorSpace;
          });
        }
      }
    });

    scene.add(model);

    // 动画
    if (gltf.animations && gltf.animations.length) {
      state.mixer = new THREE.AnimationMixer(model);
      const animList = document.getElementById("anim-list");
      gltf.animations.forEach((clip, i) => {
        const action = state.mixer.clipAction(clip);
        state.actions[clip.name] = action;
        const btn = document.createElement("button");
        btn.className = "anim-btn";
        btn.innerHTML = `${clip.name}<span class="dur">${clip.duration.toFixed(1)}s</span>`;
        btn.addEventListener("click", () => playAnimation(clip.name));
        animList.appendChild(btn);
      });
      playAnimation(gltf.animations[0].name);
    } else {
      document.getElementById("anim-list").innerHTML =
        '<div style="font-size:11px;color:#6b7280">该导出不包含动画</div>';
    }

    // 统计信息
    let meshes = 0, vertices = 0, triangles = 0, bones = 0;
    const matSet = new Set();
    model.traverse((o) => {
      if (o.isMesh || o.isSkinnedMesh) {
        meshes++;
        const g = o.geometry;
        vertices += g.attributes.position ? g.attributes.position.count : 0;
        triangles += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
        if (o.isSkinnedMesh && o.skeleton) bones = o.skeleton.bones.length;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach((m) => m && matSet.add(m.uuid));
      }
    });
    document.getElementById("info-meshes").textContent = meshes;
    document.getElementById("info-vertices").textContent = vertices.toLocaleString();
    document.getElementById("info-triangles").textContent = Math.round(triangles).toLocaleString();
    document.getElementById("info-bones").textContent = bones || "—";
    document.getElementById("info-materials").textContent = matSet.size;
    document.getElementById("info-anims").textContent = gltf.animations?.length || 0;

    buildMorphControls(model);
    buildSkeletonHelper(model);

    document.getElementById("model-info").classList.remove("hidden");
    setStatus("ok", "模型加载完成");
  },
  (ev) => {
    if (ev.total) {
      const pct = Math.round((ev.loaded / ev.total) * 100);
      setStatus("loading", `正在加载模型… ${pct}%`);
    }
  },
  (err) => {
    console.error(err);
    setStatus("err", "模型加载失败（请确认 public/model/ 下存在 gundun.gltf）");
  }
);

function setStatus(kind, text) {
  const dot = document.getElementById("load-dot");
  const t = document.getElementById("load-text");
  dot.className = "status-dot" + (kind === "ok" ? " ok" : kind === "err" ? " err" : "");
  t.textContent = text;
}

/* ---------------- 动画播放 ---------------- */
function playAnimation(name) {
  if (!state.mixer || !state.actions[name]) return;
  const next = state.actions[name];
  next.reset().play();
  if (state.currentAction && state.currentAction !== next) {
    state.currentAction.fadeOut(0.25);
  }
  next.fadeIn(0.25);
  state.currentAction = next;

  document.querySelectorAll(".anim-btn").forEach((b) => {
    b.classList.toggle("active", b.textContent.startsWith(name));
  });

  const badge = document.getElementById("anim-badge");
  badge.textContent = "▶ " + name;
  badge.classList.remove("hidden");
  clearTimeout(playAnimation._t);
  playAnimation._t = setTimeout(() => badge.classList.add("hidden"), 1600);
}

/* ---------------- BlendShape 滑块 ---------------- */
function buildMorphControls(model) {
  const wrap = document.getElementById("morph-list");
  const found = [];
  model.traverse((o) => {
    if ((o.isMesh || o.isSkinnedMesh) && o.morphTargetInfluences && o.morphTargetDictionary) {
      const names = Object.keys(o.morphTargetDictionary);
      if (names.length) found.push({ mesh: o, names });
    }
  });

  if (!found.length) {
    wrap.innerHTML = '<div style="font-size:11px;color:#6b7280">该导出不含 BlendShape</div>';
    document.getElementById("info-morphs").textContent = 0;
    return;
  }

  const total = found.reduce((s, f) => s + f.names.length, 0);
  document.getElementById("info-morphs").textContent = total;

  // 以第一个含 morph 的网格为主
  const main = found[0];
  state.morphTargets = found;
  state.morphBaseValues = main.mesh.morphTargetInfluences.slice();

  main.names.forEach((name, idx) => {
    const item = document.createElement("div");
    item.className = "morph-item";
    const label = document.createElement("label");
    label.innerHTML = `<span>${name}</span><span class="mval">0.00</span>`;
    const input = document.createElement("input");
    input.type = "range";
    input.min = 0;
    input.max = 1;
    input.step = 0.01;
    input.value = 0;
    input.addEventListener("input", () => {
      const v = parseFloat(input.value);
      label.querySelector(".mval").textContent = v.toFixed(2);
      main.mesh.morphTargetInfluences[idx] = v;
      // 其余网格同步同名
      found.slice(1).forEach((f) => {
        const j = f.names.indexOf(name);
        if (j >= 0) f.mesh.morphTargetInfluences[j] = v;
      });
    });
    item.appendChild(label);
    item.appendChild(input);
    wrap.appendChild(item);
  });
}

/* ---------------- 骨骼 ---------------- */
function buildSkeletonHelper(model) {
  let root = null;
  model.traverse((o) => {
    if (o.isSkinnedMesh && o.skeleton && !root) root = o.skeleton.bones[0];
  });
  if (!root) return;
  const helper = new THREE.SkeletonHelper(root);
  helper.visible = false;
  helper.material.linewidth = 2;
  scene.add(helper);
  state.skeletonHelper = helper;
}

/* ---------------- 显示控制 ---------------- */
const btnShaded = document.getElementById("btn-shaded");
const btnWire = document.getElementById("btn-wire");
const btnSkeleton = document.getElementById("btn-skeleton");
const btnRotate = document.getElementById("btn-rotate");
const btnBg = document.getElementById("btn-bg");
const btnReset = document.getElementById("btn-reset");

btnShaded.addEventListener("click", () => {
  state.wireframe = false;
  btnShaded.classList.add("active");
  btnWire.classList.remove("active");
  setWireframe(false);
});

btnWire.addEventListener("click", () => {
  state.wireframe = true;
  btnWire.classList.add("active");
  btnShaded.classList.remove("active");
  setWireframe(true);
});

function setWireframe(on) {
  state.model?.traverse((o) => {
    if ((o.isMesh || o.isSkinnedMesh) && o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach((m) => { m.wireframe = on; });
    }
  });
}

btnSkeleton.addEventListener("click", () => {
  if (!state.skeletonHelper) return;
  state.skeletonHelper.visible = !state.skeletonHelper.visible;
  btnSkeleton.classList.toggle("active", state.skeletonHelper.visible);
});

btnRotate.addEventListener("click", () => {
  state.autoRotate = !state.autoRotate;
  controls.autoRotate = state.autoRotate;
  controls.autoRotateSpeed = 2.5;
  btnRotate.classList.toggle("active", state.autoRotate);
});

btnBg.addEventListener("click", () => {
  state.bgIndex = (state.bgIndex + 1) % BGS.length;
  scene.background = new THREE.Color(BGS[state.bgIndex].color);
  btnBg.textContent = "背景：" + BGS[state.bgIndex].name;
});

btnReset.addEventListener("click", () => {
  camera.position.set(0.6, 1.35, 2.6);
  controls.target.set(0, 1.15, 0);
  controls.update();
});

/* ---------------- 渲染循环 ---------------- */
function resize() {
  const w = viewport.clientWidth;
  const h = viewport.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);
resize();

const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const dt = clock.getDelta();
  if (state.mixer) state.mixer.update(dt);
  controls.update();
  renderer.render(scene, camera);
}
animate();
