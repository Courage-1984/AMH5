// Scene units and the phone's coordinate frame.
import { rig } from './data.js';

export const MM = 4.40 / 78.1;   // scene units per millimetre

// Apple frame (rear glass, from the camera-side top corner, mm) to scene X/Z in scene units.
export const toScene = (xMm, yMm) => ({
  x: (rig.phone.width_mm / 2 - xMm) * MM,
  z: (yMm - rig.phone.length_mm / 2) * MM
});
