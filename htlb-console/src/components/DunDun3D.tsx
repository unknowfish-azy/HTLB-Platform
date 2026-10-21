// -*- coding: utf-8 -*-
/**
 * DunDun3D —— GMTalker DunDun 数字人 3D 渲染
 * ============================================
 * 用 @react-three/fiber + drei 加载 DunDun_animated.glb，
 * 按 avatar 状态切换 animation clip。
 *
 * 动画映射（DunDun_animated.glb 内置 clip）：
 *   idle  → daijidonghua（待机呼吸）
 *   wave  → dazhaohu（打招呼）
 *   talk  → shuohua01/02/03/04 随机（说话口型）
 *
 * 纯 Canvas 渲染，pointer-events-none 不挡交互，
 * 尺寸由外部容器控制（Chat.tsx 里 h-20 w-20 / h-32 w-32）。
 */
import { Suspense, useMemo, useEffect, useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { useGLTF, useAnimations } from '@react-three/drei';

const GLB = '/dundun/dundun.glb';

type Mood = 'idle' | 'wave' | 'talk';

const CLIP_KEY: Record<Mood, string> = {
  idle: 'daijidonghua',
  wave: 'dazhaohu',
  talk: 'shuohua', // 前缀匹配
};

function Model({ mood }: { mood: Mood }) {
  const { scene, animations } = useGLTF(GLB);
  const { actions } = useAnimations(animations, scene);
  const prevMood = useRef<Mood | null>(null);

  // talk 状态下所有 shuohua* clip
  const talkNames = useMemo(
    () => animations.map((a) => a.name).filter((n) => n.toLowerCase().startsWith('shuohua')),
    [animations],
  );

  // DunDun 默认朝向 -Z，旋转 +Y 正对观众；Y 下移让脚底对齐中心
  useEffect(() => {
    scene.rotation.y = Math.PI;
    scene.position.y = -0.9;
    scene.scale.setScalar(1);
  }, [scene]);

  // 按 mood 切 clip（每次 mood 变化触发）
  useEffect(() => {
    // 停所有正在播的
    Object.values(actions).forEach((a) => a?.stop());

    let targetName: string | undefined;
    if (mood === 'talk') {
      if (talkNames.length === 0) targetName = undefined;
      else targetName = talkNames[Math.floor(Math.random() * talkNames.length)];
    } else {
      const want = CLIP_KEY[mood];
      targetName =
        actions[want]?.getClip().name ??
        Object.keys(actions).find((n) => n.toLowerCase().includes(want.toLowerCase())) ??
        undefined;
    }

    if (targetName) {
      const a = actions[targetName]
      if (a) {
        a.reset().fadeIn(0.2).play()
      }
    } else if (Object.keys(actions).length > 0) {
      // 兜底：播第一个
      const firstName = Object.keys(actions)[0];
      console.warn(`[DunDun3D] clip for mood=${mood} not found (wanted ${targetName}), clips=`, Object.keys(actions));
      actions[firstName]?.reset().fadeIn(0.2).play();
    }
    prevMood.current = mood;
  }, [mood, actions, talkNames]);

  // 待机呼吸浮动 + 切换过渡
  useFrame(({ clock }) => {
    if (mood === 'idle') {
      scene.position.y = -0.9 + Math.sin(clock.elapsedTime * 1.5) * 0.04;
    } else {
      scene.position.y = -0.9;
    }
  });

  return <primitive object={scene} />;
}

export default function DunDun3D({ mood = 'idle', size = 80 }: { mood?: Mood; size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="pointer-events-none rounded-full overflow-hidden ring-1 ring-black/5 dark:ring-white/10 shadow-sm scale-[1.12] bg-transparent"
    >
      <Canvas
        camera={{ position: [0, 0.5, 2.2], fov: 35 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true, preserveDrawingBuffer: false }}
        onCreated={({ gl }) => {
          gl.setClearColor(0x000000, 0);
        }}
      >
        <ambientLight intensity={0.9} />
        <directionalLight position={[2, 3, 2]} intensity={1.1} />
        <directionalLight position={[-2, 1, -1]} intensity={0.4} />
        <pointLight position={[0, 1, 3]} intensity={0.6} />
        <Suspense fallback={null}>
          <Model mood={mood} />
        </Suspense>
      </Canvas>
    </div>
  );
}

useGLTF.preload(GLB);
