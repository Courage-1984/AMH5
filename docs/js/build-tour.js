// The build tour: how to put a build together, one action at a time. Only data and words are here; ui.js shows a step, arrive.js moves its
// parts in and scenes.js plays it. Which steps there are, and what they say, follows the chosen build.
//
// A step *adds* parts to the scene and may *take* some away again. Each of these is the ID of a part, 'wire:' and the two ends of a wire,
// or 'part:piece' for one of several alike. Those in a list of their own move at the same time; the others follow one another.
// *moves* are parts that are there already and are put in their place. *swing* names a movement of its own, in rig.js. *alone* shows nothing but these and what the step adds, as on a workbench. *look* names what to frame, from
// where, with *wires* also the wires of the step. *ways* names the side for a part that comes from another one. Holes, pins and values come from the layouts and the netlist, never typed in here.
import { netlist, rig } from './data.js';
import { espBoard } from './state.js';

const { boards, controls, hub, adapter, cradle } = rig;
export const textOf = (value, state) => (typeof value === 'function' ? value(state) : value);

// --- What is in a build ---
const two = (s) => s.audio === 'two_input', one = (s) => s.audio === 'one_box', small = (s) => s.audio === 'small_box';
const pathC = (s) => s.paths.C, pathB = (s) => !s.paths.C, card = (s) => small(s) && pathB(s), mixed = (s) => !one(s);
// Which prints the present choice needs, also where it is no build but a mix of one's own.
export const printKeys = ({ audio, paths }) => {
  const needless = { mixer_tray: audio === 'one_box', card_tray: audio !== 'small_box' || paths.C, path_c_tray: !paths.C };
  return Object.keys(cradle.modules_mm).filter((name) => !needless[name]);
};
export const printsNow = (state) => printKeys(state).length;
const boxOf = { two_input: 'umc202hd', one_box: 'umc404hd', small_box: 'uca222' };
const BOX = { two_input: 'UMC202HD', one_box: 'UMC404HD', small_box: 'UCA222' };
const builtFor = (s) => Object.keys(rig.builds).find((key) => rig.builds[key].audio === s.audio && rig.builds[key].piezo_path === (s.paths.C ? 'C' : 'B')) ?? rig.default_build;

// --- Holes, pins and wires, in words ---
const legs = (board, name) => Object.entries(boards[board].holes).filter(([end]) => end.startsWith(`${name}.`)).map(([, hole]) => hole);
const at = (board, end) => boards[board].holes[end];
const into = (board, end) => boards[board].wires_in[end];
const value = (board, name) => boards[board].parts[name].value;
const pinName = (end) => { const [header, n] = end.split('.')[1].split('-'), name = netlist.esp32_headers[header][n - 1]; return `${/^\d+$/.test(name) ? `GPIO ${name}` : name === 'G' ? 'GND' : name} (${header}-${n})`; };
const inBuild = (net, s) => (!net.setups.length || net.setups.includes(s.audio)) && net.path !== (s.paths.C ? 'B' : 'C');
const segments = (s) => netlist.nets.filter((n) => inBuild(n, s)).flatMap((net) => net.ends.slice(1).map((to, i) => ({ net, from: net.ends[net.star ? 0 : i], to })));
const wire = ({ from, to }) => `wire:${from}>${to}`;
const onBoard = (key) => { const here = new Set([...Object.keys(boards[key].pins)]); return (end) => here.has(end); };
// The links on one board; every wire between two owners, such as the plug and the mixer.
const links = (key) => (s) => segments(s).filter(({ from, to }) => onBoard(key)(from) && onBoard(key)(to)).map(wire);
const between = (a, b) => (s) => segments(s).filter(({ from, to }) => (a.test(from) && b.test(to)) || (b.test(from) && a.test(to))).map(wire);
// The one wire of a net that comes from the ESP32-S3.
const espWire = (name) => { const net = netlist.nets.find((n) => n.name === name), i = net.ends.findIndex((e) => e.startsWith('esp32.')), other = net.ends[i ? i - 1 : 1]; return { net, esp: net.ends[i], other, key: i ? `wire:${other}>${net.ends[i]}` : `wire:${net.ends[i]}>${other}` }; };

// --- Where to look from ---
const ABOVE = [-0.2, 0.9, 0.55], LEFT = [-0.55, 0.75, 0.6], BELOW = [-0.25, -0.85, 0.5], REAR = [-0.3, 0.8, -0.6];
const LOOK = {
  rig: { from: [0.22, 0.85, 0.8] }, hub: { parts: ['hub_breadboard', 'sensor_connector', 'sensor_hub'], from: [0.12, 0.92, 0.6] },
  sync: { parts: ['control_board', 'pod_plug', 'sync_socket'], from: [0.45, 0.9, 0.35] }, pod: { parts: ['pod_board', 'button_pod'], from: ABOVE }, mixer: { parts: ['mixer_board', 'mixer_tray'], from: [0.25, 0.9, 0.55] },
  pathc: { parts: ['pathc_circuit', 'pathc_plug'], from: [0.1, 0.9, 0.6] }, base: { parts: ['electronics_base', 'hub_tray', 'esp32_tray', 'path_c_tray'], from: ABOVE },
  esp: { parts: ['esp32', 'esp32_tray', 'sensor_hub', 'control_board'], from: [-0.1, 0.95, 0.4] }, phone: { parts: ['phone', 'sensor_jig', 'mems', 'piezo'], from: [-0.15, 0.9, 0.55] },
  cradle: { parts: ['cradle_shell', 'cradle_arm'], from: [0.3, 0.8, 0.75] }, under: { parts: ['cradle_shell', 'cradle_hatch', 'hatch_buttons'], from: [-0.12, -0.85, -0.42] },
  arm: { parts: ['cradle_arm', 'adapter_saddle', 'lightning_adapter'], from: [0.75, 0.75, 0.45] }, box: { parts: ['umc202hd', 'umc404hd', 'uca222', 'jack_plugs', 'rca_plugs'], from: [0.1, 0.75, 0.75] }
};

export const CHAPTERS = {
  ready: 'Get ready', cradle: 'Phone cradle', base: 'Base and trays', trial: 'Hub on the breadboard', boards: 'Small boards', wires: 'Wire the ESP32-S3',
  test: 'Test it', solder: 'Solder the hub', sensors: 'Sensors on the phone', phone: 'Phone into the cradle', sound: 'Sound', done: 'Confirm'
};
const IRON = 'Soldering iron', METER = 'Multimeter', HANDS = 'Your hands', DRIVER = 'Screwdriver';

// A resistor, capacitor, fuse or diode on a board: its holes are its instructions.
const resistor = (board, name, look, more = {}) => ({
  id: name, title: `${name.toUpperCase()}, ${value(board, name)}`, look, adds: [name], tool: board === 'hub' ? HANDS : IRON,
  text: `Put ${name.toUpperCase()} in holes ${legs(board, name).join(' and ')}. Either way round is right.`, check: `Its bands are ${rig.resistors[value(board, name)].bands.join(', ')}`, ...more
});
const diode = (board, name, look, more = {}) => ({
  id: name, title: `${name.toUpperCase()}, ${value(board, name)}`, look, adds: [name], tool: board === 'hub' ? HANDS : IRON,
  text: `Put ${name.toUpperCase()} in, with its band at hole ${at(board, `${name}.cathode`)} and the other end in ${at(board, `${name}.anode`)}.`, check: `The band is at ${at(board, `${name}.cathode`)}`, ...more
});
// One wire from the ESP32-S3 to a hole.
const lead = (name, board, more = {}) => {
  const { net, esp, other, key } = espWire(name);
  return { id: `wire-${name.toLowerCase().replace('_', '-')}`, title: `${net.colour[0].toUpperCase()}${net.colour.slice(1)}: ${pinName(esp).split(' (')[0]}`, look: 'esp', adds: [key], nets: [name], tool: IRON,
    text: `Solder the ${net.colour} wire to ${pinName(esp)}, from above. Its other end goes ${board === 'hub' ? 'into the breadboard, hole ' : `into hole `}${into(board, other)}${{ hub: '', sync: ' of the sync board', path_c: ' of the Path C board' }[board]}.`, drawing: 'leads-sensors', ...more };
};
const HUB_WIRES = ['GND', 'MISO', 'SCK', 'MOSI', 'CS', '3V3'], SYNC_WIRES = ['BTN_SYNC', 'BTN_MARK', 'LED', 'PULSE', 'GND_SYNC', 'GND_BTN'], C_WIRES = ['3V3_C', 'ADC', 'GND_C'];
const hubWires = HUB_WIRES.map((name) => espWire(name).key);
const HUB_SMALL = ['r12', 'r10', 'r11', 'r13', 'f1', 'c2', 'c3'], hubPiezo = (s) => (pathC(s) ? [] : ['r1', 'd3', 'd4', ...(card(s) ? ['cap_1uf'] : [])]);
const PIEZO_IN = { two_input: 'input 2 on INST', one_box: 'input 3 on INST', small_box: 'the pink jack of the sound card' };
const piezoPlug = (s) => (card(s) ? ['trs_plug'] : two(s) ? ['jack_plugs:input2'] : one(s) ? ['jack_plugs:input3'] : []);
const piezoWires = (s) => between(/^(hub|c1)\.|^d4\./, /^(umc|umc202|trs)\./)(s);

const FOAM = ['cradle_pads', 'cradle_bumpers', 'adapter_saddle', 'arm_foot'];
// Every step of every build. *when* leaves out what a build does not need.
const ALL = [
  // --- Get ready: the finished rig, as a goal ---
  { id: 'meet', chapter: 'ready', title: 'What you will build', mine: 'buy', finished: true, look: 'rig', drawing: (s) => `connect-${builtFor(s)}`, demo: 'take',
    text: (s) => `This is the finished rig. It needs ${printsNow(s)} different prints and the parts in My build.${pathC(s) ? ' This build is not recommended: read Path C in the bench checks first.' : ''}`, check: 'Every part on the list is here' },
  { id: 'measure', chapter: 'ready', title: 'Measure your parts', mine: 'measure', finished: true, look: 'arm', tool: 'Callipers', drawing: 'part-adapter',
    text: 'Type the size of each part into My build. It says at once whether the part fits its print. Then enter the sizes in config.py.', check: 'No print says “Measure first” any more' },
  { id: 'foam-test', chapter: 'ready', title: 'Test the foam', finished: true, alone: ['cradle_shell', 'cradle_hatch', 'hatch_buttons', 'cradle_arm', ...FOAM], look: { parts: ['cradle_shell', 'cradle_pads', 'cradle_bumpers'], from: [0.3, 0.9, 0.6] }, tool: 'Kitchen scale', drawing: 'part-foam',
    text: 'Cut a block of 50 × 50 mm, 15 mm tall, and rest 370 g on it. Then push the adapter\'s cable 5 mm on the scale.', check: 'The foam sinks 0.7 to 1.4 mm, and the scale reads 50 g or less' },
  { id: 'print', chapter: 'ready', title: 'Print the pieces', finished: true, alone: (s) => printKeys(s).map((key) => rig.prints[key].part), look: 'rig', colours: true, tool: 'Bambu Lab A1', drawing: 'print-phone-cradle',
    text: (s) => `Print the small test pieces of gate 3 first. Then print the ${printsNow(s)} pieces, in PETG and without supports. Each is marked with its name.`, check: 'Every test piece fits' },
  { id: 'cut', chapter: 'ready', title: 'Cut boards and foam', finished: true, alone: ['control_board', 'pod_board', 'sensor_hub', 'mixer_board', 'pathc_circuit', 'cradle_arm', ...FOAM], look: 'rig', tool: 'Fine saw, sharp knife', drawing: 'true-size-boards',
    text: 'Print the A4 templates at 100 %. Cut the perfboards and the foam pieces to them.', check: 'The 50 mm bar on the paper is 50 mm long' },

  // --- The cradle ---
  { id: 'feet', chapter: 'cradle', title: 'Feet under the cradle', adds: ['cradle_shell'], look: 'cradle', far: 60, drawing: 'print-phone-cradle', tool: HANDS,
    text: 'Stick four rubber feet under the phone cradle, one near each corner. Stand it on the desk, its arm towards you.', check: 'It does not rock' },
  { id: 'hatch-buttons', chapter: 'cradle', title: 'Two hatch buttons', adds: ['hatch_buttons'], from: [0, -1, 0], far: 24, look: 'under', tool: DRIVER, drawing: 'print-hatch-button',
    text: `Hold each button under its hole and turn a countersunk M3 × ${cradle.hatch_screw_mm[0]} mm nylon screw up through it into the boss.`, check: 'Each turns with one finger and stays where you leave it' },
  { id: 'arm', chapter: 'cradle', title: 'The arm', adds: ['cradle_arm'], look: 'arm', far: 40, tool: DRIVER, drawing: 'print-cradle-arm',
    text: 'Drop the arm over the two pegs on the cradle\'s lip. Fix it with two M3 × 6 mm nylon screws, fingertip tight.', check: 'It does not move on the lip' },
  { id: 'arm-foam', chapter: 'cradle', title: 'Foam on the arm', adds: ['adapter_saddle', 'arm_foot'], ways: { arm_foot: [0, 0, 1] }, look: 'arm', far: 22, tool: HANDS, drawing: 'part-foam',
    text: 'Lay the three saddle pieces in the trough. Stick the foam foot under the arm\'s far end.', check: 'A sheet of paper is held under each rubber foot' },
  { id: 'pads', chapter: 'cradle', title: 'Six foam pads', adds: ['cradle_pads'], look: { parts: ['cradle_shell', 'cradle_pads'], from: [0.1, 0.95, 0.4] }, far: 50, tool: HANDS, drawing: 'part-foam',
    text: 'Set the six pads on the floor by the template. Use the soft foam that passed the test, never foam tape.', check: 'None covers the hatch or a vent' },
  { id: 'bumpers', chapter: 'cradle', title: 'Six foam bumpers', adds: ['cradle_bumpers'], look: { parts: ['cradle_shell', 'cradle_bumpers'], from: [0.1, 0.95, 0.4] }, far: 40, tool: HANDS, drawing: 'part-foam',
    text: 'Set one bumper in each corner and one halfway along each long wall.', check: 'They stand level with the top of the wall' },

  // --- The base and what stands beside it ---
  { id: 'base', chapter: 'base', title: 'The electronics base', adds: ['electronics_base'], look: { parts: ['electronics_base', 'cradle_shell'], from: ABOVE }, from: [-1, 0, 0], far: 90, tool: HANDS, drawing: (s) => `rig-${builtFor(s)}`,
    text: `Stick four feet under the base. Stand it left of the cradle, ${cradle.cradle_gap_mm} mm away and level with its front.`, check: 'Nothing but its own arm touches the cradle' },
  { id: 'trays', chapter: 'base', title: 'Trays on the base', adds: (s) => ['hub_tray', 'esp32_tray', ...(pathC(s) ? ['path_c_tray'] : [])], look: 'base', far: 50, tool: DRIVER, drawing: 'print-electronics-base',
    text: (s) => `Drop the ${pathC(s) ? 'three' : 'two'} trays over their pegs. Fix each with one M3 × 6 mm nylon screw.`, check: 'They sit flat and do not rattle' },
  { id: 'beside', chapter: 'base', title: 'What stands beside it', adds: (s) => ['button_pod', ...(mixed(s) ? [['mixer_tray', 'module_foam:mixer']] : []), ...(card(s) ? ['card_tray'] : []), boxOf[s.audio]], look: 'rig', far: 70, tool: HANDS, drawing: (s) => `rig-${builtFor(s)}`,
    text: (s) => `Stick feet under ${one(s) ? 'the button pod' : card(s) ? 'the button pod, the mixer tray and the card tray' : 'the button pod and the mixer tray'}${mixed(s) ? ', and foam tape in the mixer tray' : ''}. Set them out by the drawing, and the ${BOX[s.audio]} with its inputs towards you.`, check: 'Every place matches the drawing' },

  // --- The hub on the breadboard ---
  { id: 'breadboard', chapter: 'trial', title: 'The mini breadboard', adds: ['sensor_hub', 'hub_breadboard'], together: true, look: 'hub', far: 40, tool: HANDS, drawing: 'board-hub-breadboard',
    text: 'Lay the breadboard in its tray with column a towards the phone and row 1 towards the laptop.', check: 'Column a faces the phone' },
  { id: 'sockets', chapter: 'trial', title: 'Two sockets', adds: ['sensor_connector'], look: 'hub', tool: HANDS, drawing: 'board-hub-breadboard',
    text: (s) => `Push the 6-way socket into ${at('hub', 'hub_a.1')} to ${at('hub', 'hub_a.6')}${pathC(s) ? '' : ` and the 2-way one into ${at('hub', 'hub_b.1')} and ${at('hub', 'hub_b.2')}`}. They open towards the phone.`, check: 'All pins are in, none is bent' },
  resistor('hub', 'r12', 'hub'), resistor('hub', 'r10', 'hub'), resistor('hub', 'r11', 'hub'), resistor('hub', 'r13', 'hub'),
  { id: 'f1', title: 'F1, the fuse', adds: ['f1'], look: 'hub', tool: HANDS, text: `Bend the legs of the yellow fuse apart and put them in ${legs('hub', 'f1').join(' and ')}.`, check: `It is marked for ${hub.fuse_hold_ma} mA` },
  { id: 'c2', title: 'C2, 10 µF', adds: ['c2'], look: 'hub', tool: HANDS, text: `Put C2 in ${legs('hub', 'c2').join(' and ')}, leaning a little towards column e.`, check: 'It is a ceramic one, not an electrolytic' },
  { id: 'c3', title: 'C3, 100 nF', adds: ['c3'], look: 'hub', tool: HANDS, text: `Put C3 in ${legs('hub', 'c3').join(' and ')}, beside C2.`, check: 'It is marked 104' },
  { id: 'jumpers-a', title: 'Ground jumpers', adds: ['hub_jumpers:0', 'hub_jumpers:1'], look: 'hub', tool: HANDS, text: 'Link f1 to e1, and b1 to b7. They carry the ground to both capacitors.', check: 'Nothing links row 6 to row 7 but the capacitors' },
  resistor('hub', 'r1', 'hub', { when: pathB, tool: `${HANDS}, multimeter`, check: 'It reads 1 MΩ before the diodes go in' }),
  diode('hub', 'd3', 'hub', { when: pathB }), diode('hub', 'd4', 'hub', { when: pathB, check: 'Its band points the other way from D3\'s' }),
  { id: 'c1', title: 'C1, 1 µF film', adds: ['cap_1uf'], when: card, look: 'hub', tool: HANDS, text: `Put C1 in ${legs('hub', 'c1').join(' and ')}, leaning a little towards column h.`, check: 'It is a film capacitor: a box, usually red' },
  { id: 'jumpers-b', title: 'Piezo jumpers', adds: ['hub_jumpers:2', 'hub_jumpers:3', 'hub_jumpers:4'], when: pathB, look: 'hub', tool: HANDS, text: 'Link d9 to f9, d10 to d14, and e14 to f14.', check: 'No link joins rows 1 or 7 to rows 10 or 14' },

  // --- The small boards ---
  { id: 'sync-board', chapter: 'boards', title: 'Sync board: sockets', adds: ['control_board', 'pod_plug', 'sync_socket'], alone: [], look: 'sync', tool: IRON, drawing: 'board-sync',
    text: `Stick on four nylon feet. Solder the 4-way socket into ${at('sync', 'pod.1')} to ${at('sync', 'pod.4')}, and the 3.5 mm socket with its sleeve pin in ${at('sync', 'sync.sleeve')}.`, check: 'Its round nose stands clear of the edge' },
  { id: 'sync-resistors', title: 'Sync board: resistors', adds: ['r14', 'r15', 'r5', 'r6', 'r7'], alone: ['control_board', 'pod_plug', 'sync_socket'], look: 'sync', tool: IRON, drawing: 'board-sync',
    text: `Solder R14, R15 and R5 (1 kΩ) into rows 25, 23 and 21, R6 (10 kΩ) into row 19, and R7 (1 kΩ) into row 17.`, check: 'Only R6 has a red band' },
  { id: 'sync-links', title: 'Sync board: links', adds: (s) => [links('sync')(s)], alone: ['control_board', 'pod_plug', 'sync_socket', 'r14', 'r15', 'r5', 'r6', 'r7'], look: { parts: ['control_board'], from: BELOW }, tool: `${IRON}, bare wire`, drawing: 'board-sync',
    text: 'Turn the board over. Solder the bare links as the drawing shows its solder side.', check: 'No two links touch' },
  { id: 'pod-board', title: 'Pod board: parts', adds: ['pod_board', 'button_sync', 'button_mark', 'status_led'], alone: [], look: 'pod', tool: IRON, drawing: 'board-pod',
    text: `Cut the pegs off both switches and solder them in. The light's short leg goes in ${at('pod', 'led1.cathode')}, its long one in ${at('pod', 'led1.anode')}.`, check: 'SYNC is on the left' },
  { id: 'pod-links', title: 'Pod board: links', adds: (s) => [links('pod')(s)], alone: ['pod_board', 'button_sync', 'button_mark', 'status_led'], look: { parts: ['pod_board'], from: BELOW }, tool: `${IRON}, bare wire`, drawing: 'board-pod',
    text: 'Turn it over and solder the links as drawn. Then lay it in the pod.', check: 'SYNC beeps only while it is pressed, and so does MARK' },
  { id: 'pod-lead', title: 'The pod\'s lead', adds: (s) => ['pod_lead', between(/^pod\./, /^(sw\d|led1)\./)(s)], look: { parts: ['button_pod', 'control_board', 'pod_lead'], from: ABOVE }, tool: `${IRON}, crimping tool`, drawing: (s) => `leads-${builtFor(s)}`,
    text: `Solder the four-core lead to ${['led1.cathode', 'sw1.1', 'sw2.1', 'led1.anode'].map((end) => into('pod', end)).join(', ')}: ground, SYNC, MARK, light. Crimp its 4-way plug, push it in, and tie the lead at both ends.`, check: 'A pull on the lead stops at the ties' },
  { id: 'mixer-board', title: 'Mixer: parts', when: mixed, adds: (s) => ['mixer_board', 'mixer_jack', ...(two(s) ? ['mixer_sync_jack'] : []), 'r8', 'r9'], alone: [], look: 'mixer', tool: IRON, drawing: (s) => (two(s) ? 'board-mixer-umc202hd' : 'board-mixer-uca222'),
    text: (s) => `Solder in the PHONE socket${two(s) ? ' at one end and the SYNC socket at the other' : ''}. R8 goes in ${legs('mixer', 'r8').join(' and ')}, R9 in ${legs('mixer', 'r9').join(' and ')}.`, check: (s) => (two(s) ? 'Both sockets are labelled' : 'Both resistors read 1 kΩ') },
  { id: 'mixer-links', title: 'Mixer: links', when: mixed, adds: (s) => [links('mixer')(s)], alone: (s) => ['mixer_board', 'mixer_jack', ...(two(s) ? ['mixer_sync_jack'] : []), 'r8', 'r9'], look: { parts: ['mixer_board'], from: [-0.3, -0.85, 0.4] }, tool: `${IRON}, bare wire`, drawing: (s) => (two(s) ? 'board-mixer-umc202hd' : 'board-mixer-uca222'),
    text: 'Turn it over and solder the links as drawn. Then lay the board on its foam tape, in the tray.', check: 'Tip and ring of PHONE read about 2 kΩ between them' },
  { id: 'mixer-lead', title: 'The mixer\'s lead', when: mixed, adds: (s) => [[...between(/^(r9|mixer)\./, /^(umc202|uca)\./)(s), two(s) ? 'jack_plugs:input1' : 'rca_plugs:input_l']], look: { parts: ['mixer_board', 'umc202hd', 'uca222'], from: ABOVE }, tool: IRON, drawing: (s) => `leads-${builtFor(s)}`,
    text: (s) => `Tie the shielded lead to the tray, then solder it: signal in ${into('mixer', 'r9.2')}, shield in ${into('mixer', 'mixer.gnd')}. Its plug goes into ${two(s) ? 'input 1, set to LINE' : 'the white input'}.`, check: 'Its sleeve and the board\'s ground beep' },
  { id: 'pathc-board', title: 'Path C board: parts', when: pathC, adds: ['pathc_circuit', 'pathc_plug', 'r2', 'r3', 'r4', 'd1', 'd2'], alone: [], look: 'pathc', tool: IRON, drawing: 'board-path-c',
    text: `Solder R2, R3 and R4 first. Then D1, its band at ${at('path_c', 'd1.cathode')}, and D2, its band at ${at('path_c', 'd2.cathode')}. The socket opens towards the phone.`, check: 'R2 and R3 read 1 MΩ each before the diodes go in' },
  { id: 'pathc-links', title: 'Path C board: links', when: pathC, adds: (s) => [links('path_c')(s)], alone: ['pathc_circuit', 'pathc_plug', 'r2', 'r3', 'r4', 'd1', 'd2'], look: { parts: ['pathc_circuit'], from: BELOW }, tool: `${IRON}, bare wire`, drawing: 'board-path-c',
    text: 'Turn it over and solder the links as drawn. Then lay the board in its tray.', check: 'No two links touch' },

  // --- The ESP32-S3 ---
  { id: 'esp32', chapter: 'wires', title: 'The ESP32-S3', adds: ['esp32'], look: 'esp', far: 40, tool: HANDS, drawing: () => `esp32-tray-${espKey()}`,
    text: 'Stand the board on its two rests, USB towards the laptop. Press until both side hooks click. Leave USB unplugged.', check: 'Nothing touches the antenna' },
  { id: 'cap-5v', title: 'A cap on 5V', adds: ['esp32_5v'], look: { parts: ['esp32_5v'], from: [-0.1, 0.95, 0.4] }, far: 20, tool: HANDS, drawing: () => `esp32-${espKey()}`,
    text: 'Slide a piece of heat-shrink over the 5V pin, J1-21. No wire ever goes there: 5 V destroys the sensor.', check: 'J1-22 beside it, GND, is not covered' },
  { id: 'sync-in', title: 'Sync board into the base', adds: ['module_foam:sync'], moves: ['control_board'], look: 'base', far: 40, tool: HANDS, drawing: 'print-electronics-base',
    text: 'Stick foam tape in the outer strip and lay the sync board on it, its SYNC OUT socket at the gap in the wall.', check: 'The stops hold it at both ends' },
  ...HUB_WIRES.map((name) => lead(name, 'hub', name === '3V3' ? { check: 'Red is on 3V3, never on 5V' } : {})),
  ...SYNC_WIRES.map((name) => lead(name, 'sync')),
  ...C_WIRES.map((name) => lead(name, 'path_c', { when: pathC, look: { parts: ['esp32', 'pathc_circuit'], from: ABOVE } })),

  // --- Tests ---
  { id: 'look', chapter: 'test', title: 'Look before power', look: 'base', tool: 'Your eyes', drawing: 'path-a-mems-spi',
    text: 'USB is unplugged and nothing is on the phone. Compare every wire with the drawing once more.', check: 'The 5V pin has its cap and no wire near it' },
  { id: 'shorts', title: 'No short circuits', nets: ['3V3', 'GND'], look: 'esp', tool: METER, drawing: 'path-a-mems-spi',
    text: 'Set the meter to beep. Test 3V3 against GND, on the ESP32-S3 and on the hub, then every two neighbouring pins of the 6-way socket.', check: 'No steady beep anywhere' },
  { id: 'through', title: 'Each wire arrives', nets: HUB_WIRES, look: 'esp', tool: METER, drawing: 'path-a-mems-spi',
    text: `Measure from each ESP32-S3 pin to its pin on the 6-way socket.`, check: `GND beeps, signals read ${hub.signal_series_ohms} Ω, and 3V3 reads ${Math.floor(hub.fuse_min_ohms)} to ${hub.fuse_max_ohms} Ω` },
  { id: 'grounds', title: 'Two separate grounds', when: pathB, look: 'hub', tool: METER, drawing: 'board-hub-breadboard',
    text: `Test ${at('hub', 'hub_a.1')} against ${at('hub', 'hub_b.2')}: the accelerometer's ground and the piezo's. Compare the bands of D3 and D4.`, check: 'No beep, and the two bands point opposite ways' },
  { id: 'diodes-c', title: 'Path C before power', when: pathC, look: 'pathc', tool: METER, drawing: 'board-path-c',
    text: `Measure from node A, hole ${at('path_c', 'r4.1')}, to GPIO 4. If it beeps, the wire is on the wrong side of R4: stop.`, check: 'It reads about 10 kΩ' },
  { id: 'buttons', title: 'Both buttons', nets: ['BTN_SYNC', 'BTN_MARK', 'GND_BTN'], look: { parts: ['button_pod', 'pod_board', 'control_board'], from: ABOVE }, tool: METER, drawing: 'buttons-and-sync',
    text: `Measure GPIO ${controls.sync_gpio} and GPIO ${controls.mark_gpio} against GND while you press each button. Bend the lead a little too.`, check: 'About 1 kΩ while pressed, nothing otherwise' },
  { id: 'power', title: 'First power', adds: [['usb_cable', 'laptop', 'wire:esp32.USB>laptop.USB_1']], look: 'esp', tool: METER, drawing: () => `esp32-${espKey()}`,
    text: (s) => `Plug the cable into ${espBoard().sockets.length > 1 ? 'the socket marked USB' : 'the board'}. Measure pin 6 against pin 1 of the 6-way socket.${pathC(s) ? ' Node A on the Path C board must read about 1.6 V.' : ''}`, check: 'It reads 3.2 to 3.4 V, and after a minute nothing is warm' },
  { id: 'gap', title: 'What cannot be tested yet', look: 'hub', tool: 'A pen',
    text: 'The accelerometer only answers to a program, and none is written before you approve the rig. The bench checks hold your decision about that.', check: 'You have read it and written down your choice' },

  // --- The hub, soldered ---
  { id: 'unplug', chapter: 'solder', title: 'Take out the breadboard', board: 'soldered', takes: (s) => ['usb_cable', 'wire:esp32.USB>laptop.USB_1', 'hub_breadboard', 'sensor_hub', 'sensor_connector', ...HUB_SMALL, ...hubPiezo(s), 'hub_jumpers:0', 'hub_jumpers:1', ...(pathC(s) ? [] : ['hub_jumpers:2', 'hub_jumpers:3', 'hub_jumpers:4']), ...hubWires], look: 'base', tool: HANDS, drawing: 'board-hub-breadboard',
    text: 'Unplug USB. Take a photo, loosen the six wires and lift the breadboard out.', check: 'USB is unplugged' },
  { id: 'solder-parts', title: 'Same parts, same holes', adds: (s) => ['sensor_hub', 'sensor_connector', ...HUB_SMALL, ...hubPiezo(s)], look: 'hub', tool: IRON, drawing: 'board-hub-soldered',
    text: 'Move each part from the breadboard to the same hole of the perfboard, and solder it. Start with the lowest parts.', check: 'Every hole matches the drawing' },
  { id: 'solder-links', title: 'Hub: links', adds: (s) => [links('hub')(s)], alone: (s) => ['sensor_hub', 'sensor_connector', ...HUB_SMALL, ...hubPiezo(s)], look: { parts: ['sensor_hub'], from: BELOW }, tool: `${IRON}, bare wire`, drawing: 'board-hub-soldered',
    text: 'Solder an insulated jumper from b1 to b7 on top. Turn the board over and solder the bare links as drawn.', check: 'No two links touch' },
  { id: 'solder-wires', title: 'Six wires back', adds: [hubWires], nets: HUB_WIRES, look: 'esp', tool: IRON, drawing: 'board-hub-soldered',
    text: 'Lay the hub in its tray. Solder the six wires into column i again: black, green, orange, blue, purple, red from row 1 to 6.', check: 'The order of the colours matches the drawing' },
  { id: 'piezo-lead', title: 'The piezo\'s lead', when: pathB, adds: (s) => [...(card(s) ? ['soundcard'] : []), ['piezo_lead', ...piezoWires(s)], ...piezoPlug(s)], look: { parts: ['sensor_hub', 'soundcard', 'umc202hd', 'umc404hd'], from: ABOVE }, tool: IRON, drawing: (s) => `leads-${builtFor(s)}`,
    text: (s) => `Solder the shielded lead into ${into('hub', card(s) ? 'hub.mic' : 'hub.inst')} and its shield into ${into('hub', 'hub.shield')}. Tie it on the base, and plug it into ${PIEZO_IN[s.audio]}.`, check: 'It stays 20 mm away from the buttons' },
  { id: 'retest', title: 'Test it again', adds: [['usb_cable', 'wire:esp32.USB>laptop.USB_1']], look: 'esp', tool: METER, drawing: 'board-hub-soldered',
    text: 'Repeat every check before power. Then plug in USB and measure pin 6 against pin 1 again.', check: 'It reads 3.2 to 3.4 V, and nothing is warm' },

  // --- The sensors ---
  { id: 'sensor-leads', chapter: 'sensors', title: 'The sensors\' leads', takes: ['usb_cable', 'wire:esp32.USB>laptop.USB_1'], look: { parts: ['sensor_connector', 'sensor_hub'], from: [0.6, 0.75, 0.4] }, tool: `${IRON}, crimping tool`, drawing: 'leads-sensors',
    text: 'Unplug USB. Solder six wires to the accelerometer from the chip\'s side and two to the piezo. Crimp the 6-way and the 2-way plug.', check: 'Pin 1 is black on the 6-way plug, and red on the 2-way' },
  { id: 'phone-down', title: 'Phone on its face', aside: true, adds: ['phone'], look: 'phone', far: 60, tool: 'Microfibre cloth', drawing: 'iphone-rear',
    text: 'Lay the phone face down on a clean cloth, with nothing in its port. Wipe the rear glass dry and clean.', check: 'No dust is left on the glass' },
  { id: 'jig', title: 'The jig', aside: true, adds: ['sensor_jig'], from: [0, 0.35, 1], far: 45, look: 'phone', tool: HANDS, drawing: 'sensor-placement',
    text: 'Hook the jig over the bottom edge and the edge with the volume buttons.', check: 'It lies flat and touches both edges' },
  { id: 'mems', title: 'The accelerometer', aside: true, adds: [['mems', 'mount_tape']], far: 45, look: { parts: ['mems', 'piezo', 'sensor_jig'], from: [-0.1, 0.95, 0.4] }, tool: 'Thin removable tape', drawing: 'sensor-placement',
    text: 'Insulate the board\'s flat side. Tape it down chip up, VIN towards the piezo, against its finger and the bar of the jig.', check: 'The X arrow on the board points at the bottom edge' },
  { id: 'piezo', title: 'The piezo disc', aside: true, adds: ['piezo'], far: 45, look: { parts: ['mems', 'piezo', 'sensor_jig'], from: [-0.1, 0.95, 0.4] }, tool: 'Thin removable tape', drawing: 'sensor-placement',
    text: 'Tape the disc down, white side up, against its finger and the bar. Press on the brass rim only.', check: 'Nothing presses on the white ceramic' },
  { id: 'jig-off', title: 'Take the jig off', aside: true, takes: ['sensor_jig'], from: [0, 0, 1], far: 60, look: 'phone', tool: HANDS, drawing: 'sensor-placement',
    text: 'Slide the jig off towards the bottom edge, without lifting it over the wires.', check: 'Neither sensor has moved' },

  // --- The phone goes in ---
  { id: 'hatch', chapter: 'phone', title: 'Close the hatch', aside: true, adds: ['cradle_hatch'], swing: 'hatch', look: 'under', tool: HANDS, drawing: 'print-sensor-hatch',
    text: 'Hook the hatch over the floor at one end, swing it up into its seat, and turn both buttons over it.', check: 'It lies flush and stays shut when shaken' },
  { id: 'lower', title: 'Lower the phone', lower: true, look: { parts: ['cradle_shell', 'phone'], from: [0.35, 0.7, 0.75] }, tool: HANDS, drawing: 'rig-cradle-section',
    text: 'Turn the phone screen up. Lower it onto the pads, with the sensor wires in the open slot.', check: 'Only foam touches the phone' },
  { id: 'plugs', title: 'Both sensor plugs', far: 14, adds: (s) => [['plug:A', ...between(/^hub_a\./, /^mems\./)(s)], ['plug:B', ...between(/^(hub_b|hub_c)\./, /^piezo\./)(s)]], look: { parts: ['sensor_connector', 'cradle_shell', 'cable_clips'], from: [-0.35, 0.85, 0.6] }, tool: HANDS, drawing: 'leads-sensors',
    text: (s) => `Push in the 6-way plug, then the 2-way one${pathC(s) ? ' on the Path C board' : ''}. Tie the wires to the rail outside the slot.`, check: 'The wires hang loose between the phone and the rail' },

  // --- Sound ---
  { id: 'adapter', chapter: 'sound', title: 'The Lightning adapter', adds: [['lightning_adapter', 'wire:phone.lightning>lightning_adapter.plug']], look: 'arm', from: [0, 0, 1], far: 40, tool: HANDS, drawing: 'part-adapter',
    text: `Plug it in and lay its socket in the foam saddle, ${adapter.slack_mm} mm short of full stretch.`, check: 'Its cable bows a little and never pulls' },
  { id: 'phone-lead', title: 'The phone\'s lead', adds: (s) => (one(s) ? ['phone_lead:phone_plug', between(/^phone_plug\./, /^umc\./)(s), ['jack_plugs:input1', 'jack_plugs:input2']] : ['phone_lead:phone_plug', between(/^phone_plug\./, /^mixer_plug\./)(s), 'phone_lead:mixer_plug']), look: { parts: ['phone_lead', 'cradle_arm', 'mixer_board', 'umc404hd', 'electronics_base'], from: [0.22, 0.85, 0.8], wires: true }, tool: HANDS, drawing: (s) => `leads-${builtFor(s)}`,
    text: (s) => `Plug the lead into the adapter and tie it at the end of the arm. ${one(s) ? 'Its two plugs go into inputs 1 and 2, both on LINE.' : 'The other end goes into PHONE on the mixer.'}`, check: 'A pull on the lead stops at the arm' },
  { id: 'sync-lead', title: 'The sync lead', adds: (s) => ['sync_lead:sync_plug', between(/^sync_plug\./, /^(umc|uca|mixer_sync_plug)\./)(s), two(s) ? 'sync_lead:mixer_sync_plug' : one(s) ? 'jack_plugs:input4' : 'rca_plugs:input_r'], look: { parts: ['control_board', 'mixer_board', 'umc404hd', 'uca222'], from: ABOVE }, tool: HANDS, drawing: (s) => `leads-${builtFor(s)}`,
    text: (s) => `It runs from SYNC OUT to ${two(s) ? 'the SYNC socket on the mixer' : one(s) ? 'input 4, on LINE' : 'the red input'}. ${two(s) ? 'Its plugs may be mono or stereo' : 'Its 3.5 mm plug must be mono'}.`, check: 'Phones or headphones never go in here' },
  { id: 'settings', title: 'Set the box', look: 'box', tool: HANDS, drawing: (s) => `connect-${builtFor(s)}`,
    text: (s) => (small(s) ? 'Switch MONITOR to OFF. The box has no other setting: the level is set on the phone.' : `Set the piezo's input to INST and the others to LINE. PAD off, every GAIN at its lowest, and 48 V off.`), check: (s) => (small(s) ? 'The plugs are in INPUT, not in OUTPUT' : '48 V is off') },
  { id: 'usb', title: 'USB, last of all', adds: (s) => [['usb_audio', ...segments(s).filter(({ net }) => /^USB_(?!DATA)/.test(net.name)).map(wire)], ['usb_cable', 'wire:esp32.USB>laptop.USB_1']], look: 'rig', tool: HANDS, drawing: (s) => `connect-${builtFor(s)}`,
    text: (s) => `Plug the ${BOX[s.audio]}${card(s) ? ' and the sound card' : ''} into the laptop${one(s) ? ', and its own power supply in' : ''}. The ESP32-S3 goes last.`, check: (s) => (card(s) ? 'Windows lists both audio inputs' : `Windows lists the ${BOX[s.audio]}`) },

  // --- Confirm ---
  { id: 'levels', chapter: 'done', title: 'Set the levels', look: 'box', demo: 'music', tool: 'Audacity', drawing: (s) => `connect-${builtFor(s)}`,
    text: (s) => `Play a loud song at full volume and record it.${pathC(s) ? '' : small(s) ? ' Tap the disc: the onset must be sharp.' : ' Then tap the phone firmly and turn up the piezo\'s GAIN.'}`, check: (s) => (small(s) || pathC(s) ? 'Nothing clips, and there is no hum' : 'The song does not clip, and the tap peaks between −12 and −6 dB') },
  { id: 'pulse', title: 'Can the pulse be seen?', when: two, look: 'mixer', tool: 'Audacity', drawing: 'buttons-and-sync',
    text: 'Take the GPIO 15 wire off the ESP32-S3 and touch it to 3V3 ten times while you record input 1. Then solder it back and repeat the checks before power.', check: 'Every touch stands clearly above the noise' },
  { id: 'haptics', title: 'Does it still vibrate?', look: 'phone', demo: 'click', tool: 'Music Haptics', drawing: 'rig-cradle-section',
    text: 'Play a song with Music Haptics through the whole chain. Then push the phone a few millimetres each way and let go.', check: 'It vibrates, and it swings back freely' },
  { id: 'sign', title: 'Confirm the build', look: 'rig', demo: 'take', tool: 'A pen', drawing: (s) => `rig-${builtFor(s)}`,
    text: 'Finish the bench checks and sign them. Only then is the recording code written: the trace shows what a take will look like.', check: 'The rig is built and confirmed' }
];
function espKey() { return Object.keys(rig.esp32_boards).find((key) => rig.esp32_boards[key] === espBoard()); }

// The drawing of a step that names none.
const DRAWING = { trial: 'board-hub-breadboard', solder: 'board-hub-soldered', test: 'path-a-mems-spi' };
// The steps of the chosen build, each with its chapter, its number, and its lists worked out.
export function stepsOf(state) {
  let chapter = '';
  const steps = ALL.map((step) => { chapter = step.chapter ?? chapter; return { ...step, chapter }; }).filter((step) => !step.when || step.when(state));
  return steps.map((step, index) => {
    const adds = (textOf(step.adds, state) ?? []).map((item) => [item].flat()).filter((group) => group.length), look = typeof step.look === 'string' ? LOOK[step.look] : step.look;
    return { ...step, index, adds: step.together ? [adds.flat()] : adds, takes: textOf(step.takes, state) ?? [], alone: textOf(step.alone, state), look, drawing: textOf(step.drawing, state) ?? DRAWING[step.chapter] ?? null };
  });
}
// Everything that the tour of this build ever adds.
const everything = (steps) => new Set(steps.flatMap((step) => step.adds.flat()));
// What is not in the scene at a step: whatever later steps add, and what was taken away. *before* asks for the moment before the step.
export function missingAt(steps, index, before = false) {
  const all = everything(steps), step = steps[index], here = new Set();
  if (step.finished) return new Set(step.alone ? [...all].filter((id) => !step.alone.includes(id)) : []);
  steps.slice(0, index + (before ? 0 : 1)).forEach(({ adds, takes }) => { takes.forEach((id) => here.delete(id)); adds.flat().forEach((id) => here.add(id)); });
  if (step.alone) { const shown = new Set([...step.alone, ...(before ? [] : step.adds.flat())]); here.forEach((id) => { if (!shown.has(id)) here.delete(id); }); }
  return new Set([...all].filter((id) => !here.has(id)));
}
// The hub is on the breadboard until the chapter that solders it.
export const hubAt = (steps, index) => (steps[index].finished || steps.slice(0, index + 1).some((step) => step.board === 'soldered') ? 'soldered' : 'breadboard');
