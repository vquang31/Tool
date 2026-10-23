export const NETWORKS = ['generic', 'mraid', 'applovin', 'unity', 'ironsource', 'mintegral', 'mintegral_zip', 'vungle', 'liftoff', 'facebook', 'facebook_html', 'google', 'tiktok', 'moloco', 'inmobi'];

const ascii = (text) => [...text].map((c) => c.charCodeAt(0) > 127 ? `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}` : c).join('');

export function bridgeFor(network) {
  if (['mraid', 'applovin', 'unity', 'inmobi'].includes(network)) return "window.openStore=function(u){try{if(window.mraid&&mraid.open)mraid.open(u);else window.open(u,'_blank')}catch(e){}};";
  if (network === 'ironsource') return "window.openStore=function(u){try{if(window.dapi&&dapi.openStoreUrl)dapi.openStoreUrl();else if(window.mraid&&mraid.open)mraid.open(u);else window.open(u,'_blank')}catch(e){}};";
  if (network === 'mintegral' || network === 'mintegral_zip') return "window.openStore=function(u){try{if(typeof window.install==='function')window.install();else window.open(u,'_blank')}catch(e){}};";
  if (network === 'vungle') return "window.openStore=function(){try{parent.postMessage('download','*')}catch(e){}};";
  if (network === 'liftoff') return "window.openStore=function(u){try{if(window.Liftoff&&Liftoff.open)Liftoff.open();else if(window.mraid&&mraid.open)mraid.open(u);else window.open(u,'_blank')}catch(e){}};";
  if (network === 'facebook' || network === 'facebook_html' || network === 'moloco') return "window.openStore=function(u){try{if(window.FbPlayableAd&&FbPlayableAd.onCTAClick)FbPlayableAd.onCTAClick();else window.open(u,'_blank')}catch(e){}};";
  if (network === 'google') return "window.openStore=function(u){try{if(window.ExitApi&&ExitApi.exit)ExitApi.exit();else window.open(u,'_blank')}catch(e){}};";
  if (network === 'tiktok') return "window.openStore=function(u){try{if(typeof window.openAppStore==='function')window.openAppStore();else window.open(u,'_blank')}catch(e){}};";
  return "window.openStore=function(u){try{window.open(u,'_blank')}catch(e){}};";
}

export function exportPlayable(pack, project, network = 'generic') {
  if (!NETWORKS.includes(network)) throw new Error(`Unknown network: ${network}`);
  const game = pack.export?.bundle?.(project);
  if (typeof game !== 'string') throw new Error('GamePack export.bundle(project) must return standalone JavaScript');
  const payload = JSON.stringify({ game: pack.id, project, network });
  const bridge = bridgeFor(network);
  const html = `<!doctype html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><style>html,body,#app{margin:0;width:100%;height:100%;overflow:hidden;background:#152033}canvas{display:block}</style></head><body><div id="app"></div><script>window.__PLAYABLE_GAME__=${payload};${bridge}${game}<\/script></body></html>`;
  const output = ascii(html);
  return { network, fileName: network.endsWith('_zip') || ['vungle', 'facebook', 'google', 'tiktok'].includes(network) ? 'index.html' : `${pack.id}-${network}.html`, html: output, bytes: new TextEncoder().encode(output).byteLength, warnings: ['Mock/static verification only; validate in the network preview tool.'] };
}
