// Builds ../index.html from index.src.html + sim.js + specs_all.json
const fs = require('fs'), path = require('path');
let h = fs.readFileSync(path.join(__dirname, 'index.src.html'), 'utf8');
const specs = JSON.parse(fs.readFileSync(path.join(__dirname, 'specs_all.json'), 'utf8'));
h = h.replace('/*SIM*/', () => fs.readFileSync(path.join(__dirname, 'sim.js'), 'utf8'))
     .replace('/*LEVELS*/', () => JSON.stringify(specs, null, 0).replace(/\},\{"name"/g, '},\n{"name"'));
fs.writeFileSync(path.join(__dirname, '..', 'index.html'), h);
console.log('built index.html', h.length, 'bytes');
