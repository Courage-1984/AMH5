// Constants exported from src/amh5/config.py by scripts/export_site_data.py.
// Never type a hardware number into the page: add it to config.py and re-export.
async function load(name) {
  const response = await fetch(new URL(`../data/${name}.json`, import.meta.url));
  if (!response.ok) throw new Error(`could not load ${name}.json (HTTP ${response.status})`);
  return response.json();
}

export const [rig, netlist] = await Promise.all([load('rig'), load('netlist')]);
// The buttons and the two audio boxes are wired in the netlist, but have no 3D parts yet.
netlist.nets = netlist.nets.filter((n) => n.path !== 'sync' && n.setup !== 'one_box' && !(n.path === 'audio' && n.setup));
