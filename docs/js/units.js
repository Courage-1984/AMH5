// Scene units, millimetres and the phone's coordinate frame.
import * as THREE from 'three';
import { rig } from './data.js';
import { scene } from './stage.js';

export const MM = 4.40 / rig.phone.width_mm;   // scene units per millimetre

// Everything physical is built in millimetres under this one scaled root.
export const world = new THREE.Group();
world.scale.setScalar(MM);
scene.add(world);

export const PW = rig.phone.width_mm;
export const PL = rig.phone.length_mm;
export const PD = rig.phone.depth_mm;

// Apple frame (rear glass, from the camera-side top corner) to the phone's local X/Z, in mm.
export const ax = (x) => PW / 2 - x;
export const az = (y) => y - PL / 2;
export const toScene = (xMm, yMm) => ({ x: ax(xMm) * MM, z: az(yMm) * MM });
