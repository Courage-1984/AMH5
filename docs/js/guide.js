// The build guide: the real assembly in order, one check per step.
export const STEPS = [
  { title: 'Fix the sensors', text: 'Press thin Prestik on the board corners and the brass rim. Place both sensors below the MagSafe area.',
    check: 'No putty on the white ceramic', ids: ['mems', 'piezo'] },
  { title: 'Wire the accelerometer', text: 'Unplug USB first. Connect the six wires, one per pin.',
    check: 'Red goes to 3V3, not 5V', ids: ['net:3V3', 'net:GND', 'net:SCK', 'net:MOSI', 'net:MISO', 'net:CS'] },
  { title: 'Wire the piezo', text: 'R1 goes across the piezo. C1 goes in line with the Tip.',
    check: 'The Ring terminal is empty', ids: ['passives_b', 'cap_1uf', 'trs_plug', 'net:PIEZO+', 'net:PIEZO-', 'net:MIC'] },
  { title: 'Seat the phone', text: 'Lower it onto the pads. Until the cradle is printed, use the foam rig.',
    check: 'Only the pads touch the phone', ids: ['phone', 'cradle_pads', 'cradle_shell'] },
  { title: 'Connect power and audio', text: 'Plug in the ESP32-S3, the sound card and the Lightning adapter.',
    check: 'Windows lists the COM port and microphone', ids: ['usb_cable', 'esp32', 'soundcard', 'lightning_adapter', 'laptop'] },
  { title: 'Record the first take', text: 'Keep still, tap once, play the haptics, then tap once more.',
    check: 'Both sync taps show on the trace', ids: ['phone', 'mems', 'piezo', 'laptop'], demo: 'take' }
];
