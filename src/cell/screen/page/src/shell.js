'use strict';
/* the frame around the two versions of the room: drawing surface, colours, tabs, switch and comparison */
const T = THREE, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const DATA = JSON.parse($('#lab-data').textContent);
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const phone = matchMedia('(max-width: 759px)');
const canvas = $('#view'), stage = $('#stage');
let renderer = null, lab = null;
try { renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: false }); renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap; renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); } catch (e) { $('#no3d').hidden = false; }
function tab(t) { $('#app').dataset.tab = t; $$('[data-tab-b]').forEach(b => b.setAttribute('aria-selected', b.dataset.tabB === t)); $$('[data-tab-b]').forEach(b => b.tabIndex = b.dataset.tabB === t ? 0 : -1); }
$$('[data-tab-b]').forEach((b, i, all) => { b.addEventListener('click', () => tab(b.dataset.tabB)); b.addEventListener('keydown', e => { const n = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (n) { const c = all[(i + n + all.length) % all.length]; tab(c.dataset.tabB); c.focus(); } }); });

const sysDark = matchMedia('(prefers-color-scheme: dark)');
let choice = null; try { choice = localStorage.getItem('lab-view-theme'); } catch (e) {}
function showTheme() {
  const dark = (choice ?? (sysDark.matches ? 'dark' : 'light')) === 'dark'; document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  const b = $('#theme'); b.innerHTML = `<svg class="i" aria-hidden="true"><use href="#i-${dark ? 'sun' : 'moon'}"/></svg><span>${dark ? 'Light' : 'Dark'}</span>`; b.setAttribute('aria-label', dark ? 'Use the light colours' : 'Use the dark colours'); lab?.setTheme();
}
sysDark.addEventListener('change', showTheme);
$('#theme').addEventListener('click', () => { choice = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('lab-view-theme', choice); } catch (e) {} showTheme(); });

const DIFFERENCE = {
  g: 'The robot arm serves both readers. The pipetting robot has two plate spots, one in and one out.',
  f: 'The gripper of the pipetting robot serves the picture reader. A storage rack stands next to the pipetting robot.'
};
function show(version) { const carried = lab?.state(); lab?.unmount(); $('#difference').textContent = DIFFERENCE[version]; lab = mount(version, carried); }
$$('input[name=version]').forEach(r => r.addEventListener('change', () => show(r.value)));

{ // comparison: every number comes from the build, which runs the comparison of the two layouts
  const word = ['g', 'f'], rows = [['rail', 'Rail distance', ' mm'], ['height', 'Height distance', ' mm'], ['moves', 'Arm moves', ''], ['turns', 'Turns', ''], ['own', 'Stops of the pipetting robot to move a plate', '']];
  $('#jobs').innerHTML = DATA.compare.map(j => `<table><caption>${j.name}</caption><thead><tr><td></td><th scope="col">On shelves (main)</th><th scope="col">Beside the pipetting robot</th></tr></thead><tbody>${rows.map(([k, n, u]) => `<tr><th scope="row">${n}</th>${word.map((v, i) => { const x = j[v][k], better = x < j[word[1 - i]][k]; return `<td${better ? ' class="better"' : ''}>${x}${u}${better ? ' <b>better</b>' : ''}</td>`; }).join('')}</tr>`).join('')}</tbody></table>`).join('');
  const d = $('#compare'); $('#compare-open').addEventListener('click', () => d.showModal()); $('#compare-close').addEventListener('click', () => d.close()); d.addEventListener('click', e => { if (e.target === d) d.close(); });
}
/* parts that fold away, so that the picture gets their room. The choice is kept for the next visit */
function fold(part, button, first) {
  let open = first; try { open = (localStorage.getItem('lab-view-' + part) ?? (first ? 'open' : 'closed')) === 'open'; } catch (e) {}
  const put = () => { $('#app').dataset[part] = open ? 'open' : 'closed'; button.setAttribute('aria-expanded', open); };
  button.addEventListener('click', () => { open = !open; try { localStorage.setItem('lab-view-' + part, open ? 'open' : 'closed'); } catch (e) {} put(); }); put();
}
fold('list', $('#list-toggle'), innerWidth >= 1100); fold('move', $('#move-toggle'), false);
showTheme(); tab('machines'); show($('input[name=version]:checked').value);
