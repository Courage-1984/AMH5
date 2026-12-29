// Mutable view state shared between modules.
export const state = {
  foamEnabled: true,
  showCallouts: true,
  xrayMode: false,
  pathCVisible: false,
  activePath: 'all',        // 'all', 'A', 'B' or 'C'
  explodeTarget: 0,         // 0 to 1
  explodeCurrent: 0,
  camAnim: null,
  activePulse: null,        // { type, age } while a simulated event plays
  peakGDisplay: 0,
  fingerAnim: null,
  fingerBaseY: 0
};
