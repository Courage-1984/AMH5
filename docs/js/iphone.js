// Whether this is an iPhone or iPad. Only Safari there answers yes to 'ar': Chrome, Firefox and Edge on the same phone may say no.
export const opensAr = () => Boolean(document.createElement('a').relList?.supports?.('ar'));
export const isIphone = () => opensAr() || /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);   // an iPad calls itself a Mac
