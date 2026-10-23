import { startStudio } from '../studio/app.js';
import { pickPack } from '../games/index.js';
startStudio(document.querySelector('#app'), pickPack());
