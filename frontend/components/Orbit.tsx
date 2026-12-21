"use client";

import { useEffect, useRef } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Euler, Matrix4, Vector3 } from "three";

type Props = { state?: string; level?: () => number; className?: string };

// Project a rotating cloud onto a transparent canvas. No WebGL context is
// needed on devices already running a microphone and an audio worklet.
export default function Orbit({ state = "Ready", level, className = "" }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const signal = useRef({ state, level });
  const reduced = useReducedMotion();
  useEffect(() => { signal.current = {state, level}; }, [state, level]);
  useEffect(() => {
    const el = canvas.current;
    const ctx = el?.getContext("2d");
    if (!el || !ctx) return;
    const tau = Math.PI * 2;
    const rotation = new Matrix4(), angles = new Euler(), point = new Vector3();
    const cloud: Vector3[] = [];
    let seed = 714;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const stars = Array.from({length: 140}, () => [random() * 2 - 1, random() * 2 - 1, random()]);
    for (let j = 1; j < 100; j++) {
      const lat = j * Math.PI / 100;
      const count = Math.round(235 * Math.sin(lat));
      for (let i = 0; i < count; i++) {
        const lon = tau * (i + random() * .24) / count;
        const r = .638 + .022 * Math.sin(lon * 3 + lat * 6) + .012 * Math.cos(lon * 5 - lat * 4) + .009 * random();
        cloud.push(new Vector3().setFromSphericalCoords(r, lat, lon));
      }
    }
    let last = 0, time = 0, frame = 0, visible = false, size = 0, energy = 0;
    let x = 0, y = 0, tx = 0, ty = 0;
    function draw(now: number) {
      if (!ctx || !el || !size) return;
      const {state, level} = signal.current;
      const thinking = state === "Processing" || state === "Connecting";
      const live = state === "Speaking" || state === "Listening";
      const delta = Math.min(80, now - last);
      last = now;
      time += reduced ? 0 : delta * (thinking ? .002 : .00042);
      energy += ((live && !reduced ? level?.() || 0 : 0) - energy) * .4;
      x += (tx - x) * .09;
      y += (ty - y) * .09;
      const s = size / 2;
      ctx.setTransform(s, 0, 0, s, s, s);
      ctx.clearRect(-1, -1, 2, 2);
      ctx.fillStyle = "#000";
      for (const [u,v,w] of stars) {
        ctx.globalAlpha = .1 + w * .45;
        ctx.fillRect(u + .024*Math.sin(time+v*14), v+.028*Math.cos(time+u*8), .002+w*.005, .002+w*.005);
      }
      ctx.save();
      ctx.rotate(-.36 + x*.08);
      for (let i=0;i<3;i++) {
        const a = time * (.5+i*.14) + i*2.3;
        const rx = .84 + i*.065, ry = .27+i*.13 + .06*Math.sin(time+i);
        ctx.lineWidth = .002;
        ctx.globalAlpha = .23;
        ctx.beginPath(); ctx.ellipse(0,0,rx,ry,0,0,tau); ctx.stroke();
        ctx.globalAlpha = .98;
        ctx.beginPath(); ctx.arc(rx*Math.cos(a),ry*Math.sin(a),.009+i*.003,0,tau); ctx.fill();
      }
      ctx.restore();
      rotation.makeRotationFromEuler(angles.set(.39+y*.55, time*.45+x*.8, -.51+.12*Math.cos(time)));
      const stride = size < 360 ? 3 : size < 680 ? 2 : 1;
      for (let i = 0; i < cloud.length; i+=stride) {
        point.copy(cloud[i]).applyMatrix4(rotation);
        const z = point.z;
        const wave = Math.sin(10*point.y+time*5+point.x*4);
        const k = (1 + .018*Math.sin(time*2) + energy*(.15+.1*wave) + (thinking ? .055*wave : 0))/(1-z*.23);
        let u = point.x*k, v = point.y*k;
        const pull = .065*Math.exp(-9*((tx-u)**2+(ty-v)**2))*(Math.abs(tx)+Math.abs(ty));
        u += (tx-u)*pull; v += (ty-v)*pull;
        const dot = (.005 + .0024*z + .0014*wave)*Math.sqrt(stride);
        ctx.globalAlpha = z < 0 ? .17 : .92;
        if (dot * s < 1.5) ctx.fillRect(u, v, dot, dot);
        else {
          ctx.beginPath();
          ctx.arc(u,v,dot*.53,0,tau);
          ctx.fill();
        }
      }
    }
    function loop(now:number) {
      if (now-last > 32) draw(now);
      frame = requestAnimationFrame(loop);
    }
    function refresh() {
      cancelAnimationFrame(frame);
      if (!el || !visible || document.hidden) return;
      size = Math.min(1280, Math.round(el.clientWidth * Math.min(devicePixelRatio,2)));
      el.width = el.height = size;
      draw(performance.now());
      if (!reduced) frame = requestAnimationFrame(loop);
    }
    const observer = new IntersectionObserver(([entry]) => { visible=entry.isIntersecting; refresh(); });
    const resize = new ResizeObserver(refresh);
    const move = (event: PointerEvent) => {
      const box = el.getBoundingClientRect();
      tx = (event.clientX-box.left)/box.width*2-1;
      ty = (event.clientY-box.top)/box.height*2-1;
    };
    const leave = () => { tx=ty=0; };
    observer.observe(el); resize.observe(el);
    el.addEventListener("pointermove",move);
    el.addEventListener("pointerleave",leave);
    document.addEventListener("visibilitychange",refresh);
    return () => {
      observer.disconnect(); resize.disconnect(); cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange",refresh);
      el.removeEventListener("pointermove",move); el.removeEventListener("pointerleave",leave);
    };
  }, [reduced]);
  return <motion.canvas aria-hidden="true" className={"orbit "+className} ref={canvas}
    initial={false} animate={{scale:reduced ? 1 : state==="Processing" ? .88 : state==="Speaking" ? 1.05 : 1}}
    transition={{type:"spring", stiffness:90, damping:16}} />;
}
