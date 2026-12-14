// DENI 8-bit: the world as low-detail three.js geometry. Flat-shaded Lambert materials, colours from the palette,
// one sun + sky fill, crisp low-res shadows. update(f, camera) poses everything from the frame number only.
import * as THREE from "three";
import { HERDER, spriteTexture } from "./sprites";
import { V3, camAt, leverAt, rng, shotAt, smooth, W, FPS } from "./timeline";

const PIVOT: V3 = [-4.4, 3.2, 0];
const ROPE = 5;
const mat = (hex: string) => new THREE.MeshLambertMaterial({ color: hex, flatShading: true });
const box = (w: number, h: number, d: number, m: THREE.Material, p: V3) => {
  const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(...p); o.castShadow = o.receiveShadow = true; return o;
};

export class World {
  root = new THREE.Group();
  private lever = new THREE.Group();
  private bucket: THREE.Mesh;
  private ground = new THREE.Group();
  private front = new THREE.Group();
  private rope: THREE.Mesh;
  private herder: THREE.Mesh;
  private frames: THREE.Texture[];

  constructor() {
    const sun = new THREE.DirectionalLight("#fff4dc", 2.4);
    sun.position.set(8, 14, 6); sun.castShadow = true;
    sun.shadow.mapSize.set(512, 512); // low-res shadow = pixel-art shadow edges
    Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14 });
    this.root.add(sun, new THREE.HemisphereLight("#8cb8e8", "#4a3b63", 1.1));

    // ground in two halves around the shaft (x,z in -1..1): the FRONT half (z > 0) hides in the cutaway shot, so the
    // camera sees the soil in section, the shaft, the water and the bucket. Grass tiles on top, seeded.
    const r = rng(7), dirt = mat("#7a4a2a");
    const half = (g: THREE.Group, z0: number, z1: number) => {
      const zc = (z0 + z1) / 2, d = z1 - z0;
      g.add(box(9, 12, d, dirt, [-5.5, -6, zc]), box(9, 12, d, dirt, [5.5, -6, zc]));  // left and right of the shaft
      const zs = z0 < 0 ? [-10, -1] : [1, 10];                                               // in front of / behind it
      g.add(box(2, 12, zs[1] - zs[0], dirt, [0, -6, (zs[0] + zs[1]) / 2]));
      g.add(box(2, 7.8, 1, dirt, [0, -8.1, z0 < 0 ? -0.5 : 0.5]));                          // shaft floor
      for (let x = -10; x < 10; x++) for (let z = z0; z < z1; z++) {
        if (Math.abs(x + 0.5) < 1 && Math.abs(z + 0.5) < 1) continue;
        const h = 0.25 + r() * 0.12;
        g.add(box(1, h, 1, mat(r() > 0.85 ? "#a9c25a" : "#6b8f3a"), [x + 0.5, h / 2 - 0.12, z + 0.5]));
      }
    };
    half(this.ground, -10, 0);
    half(this.front, 0, 10);
    this.ground.add(box(2, 0.4, 2, mat("#4f7fbf"), [0, -4.0, 0]));                           // water, surface at -3.8
    this.root.add(this.ground, this.front);

    // the well: post, pivot, lever. Long arm ends above the shaft (x = 0); stone counterweight on the short arm.
    this.root.add(box(0.4, 3.2, 0.4, mat("#b8743a"), [PIVOT[0], 1.6, 0]));
    this.lever.position.set(...PIVOT);
    this.lever.add(box(7, 0.22, 0.22, mat("#e8b060"), [1.2, 0, 0]));     // pole from -2.3 to +4.7 along the arm
    this.lever.add(box(0.8, 0.8, 0.8, mat("#4a3b63"), [-2.2, -0.4, 0]));  // counterweight
    this.root.add(this.lever);
    this.bucket = box(0.5, 0.5, 0.5, mat("#d24a3a"), [0, 0, 0]);
    this.rope = box(0.06, 1, 0.06, mat("#14101e"), [0, 0, 0]);
    this.root.add(this.bucket, this.rope);

    // the herder: a camera-facing sprite with two walk frames
    this.frames = HERDER.map((m) => spriteTexture(m));
    this.herder = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.8), new THREE.MeshLambertMaterial({ map: this.frames[0], transparent: true, alphaTest: 0.5 }));
    this.herder.castShadow = true;
    this.root.add(this.herder);

    // a few yurts on the horizon for scale
    for (const [x, z] of [[-8, -7], [6, -8], [8, -4]] as [number, number][]) {
      this.root.add(new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.2, 1, 8), mat("#fff4dc")).translateX(x).translateZ(z).translateY(0.5));
      this.root.add(new THREE.Mesh(new THREE.ConeGeometry(1.3, 0.8, 8), mat("#b8743a")).translateX(x).translateZ(z).translateY(1.4));
    }
  }

  update(f: number, cam: THREE.PerspectiveCamera) {
    const c = camAt(f);
    cam.position.set(...c.pos); cam.fov = c.fov; cam.lookAt(...c.look); cam.updateProjectionMatrix();

    // lever + bucket (the bucket hangs from the long end on a rope of fixed length)
    const a = leverAt(f);
    this.lever.rotation.z = a;
    const tip = new THREE.Vector3(4.7, 0, 0).applyAxisAngle(new THREE.Vector3(0, 0, 1), a).add(this.lever.position);
    this.bucket.position.set(tip.x, tip.y - ROPE, 0);
    this.rope.position.set(tip.x, tip.y - ROPE / 2, 0); this.rope.scale.y = ROPE;

    // cutaway: in shot 2 the front wall of the ground is removed so we see the shaft
    this.front.visible = !shotAt(f).cutaway;

    // herder walks in until the pull, then stands at the pole; 2-frame walk at 6 fps (pixel-art timing)
    const t = f / FPS, u = smooth(t / W.pull);
    this.herder.position.set(-9 + 4.4 * u, 0.9, 1.2);
    const walking = t < W.pull;
    (this.herder.material as THREE.MeshLambertMaterial).map = this.frames[walking ? Math.floor(f / 5) % 2 : 0];
    this.herder.rotation.y = Math.atan2(cam.position.x - this.herder.position.x, cam.position.z - this.herder.position.z); // yaw-only billboard
  }
}
