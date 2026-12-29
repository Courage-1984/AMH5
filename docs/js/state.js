// Mutable view state shared between modules.
export const state = {
  rig: 'cradle',            // 'cradle', 'foam' or 'desk'
  showCallouts: true,
  xrayMode: false,
  pathCVisible: false,
  activePath: 'all',        // 'all', 'A', 'B' or 'C'
  shellOpacity: 1,          // cradle shell: 1, 0.3 or 0
  sectionCut: false,
  showKeepOuts: false,
  explodeTarget: 0,         // 0 to 1
  explodeCurrent: 0,
  camAnim: null
};
