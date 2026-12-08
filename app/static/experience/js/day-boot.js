// Runs before the first paint so the opening scene never flashes its plain layout.
if(!matchMedia('(prefers-reduced-motion: reduce)').matches)document.getElementById('summit').classList.add('day-live');
