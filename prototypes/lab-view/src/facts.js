/* Facts shown to the reader. Sizes and heights come from the layout data and the project reports.
   kind of a problem: silent = no error is reported, error = the program gets an error, none = the machine stops answering */
function facts(isMain) {           // isMain: readers on shelves; otherwise: picture reader beside the pipetting robot
const MACHINES = [
  { id: 'starlet', group: 'Machines', name: 'Pipetting robot', model: 'Hamilton STARlet',
    does: 'Moves liquid between plates with 8 small pipettes. ' + (isMain ? 'It has two plate spots outside its left wall. Usually plates go in at spot A and come out at spot B. Its own gripper carries them between the spots and its deck.' : 'The arm leaves plates on a plate spot at its left side. Its own gripper also loads the picture reader.'),
    size: [1124, 781, 903], stations: isMain ? ['pipetting robot, spot A', 'pipetting robot, spot B'] : ['STARlet nest'], talk: 'USB cable, text commands',
    faults: [
      ['silent', 'A tip is blocked. With the default settings the machine still reports success.'],
      ['silent', 'The plate sits crooked after a move.'],
      ['error', 'Somebody opens the cover while it runs. Everything stops.']],
    basis: [['Size', 'published'], ['Position', 'proposal'], [isMain ? 'Plate spots' : 'Plate spot', 'proposal']],
    note: isMain ? 'Spot A is at 915 mm, spot B behind it at 1065 mm. The arm has little free space at both: 20 mm. The own gripper reaches 97 mm outside the left wall (published).' : 'The arm has little free space at the plate spot: 20 mm.' },
  { id: 'warm', group: 'Machines', name: 'Incubator', model: 'Cytomat 2 C450-LiN',
    does: 'Keeps plates warm. A small robot inside brings one plate at a time to a shelf outside.',
    size: [572, 511, 905], stations: ['Cytomat warm, above'], talk: 'Serial cable (RS-232)',
    faults: [
      ['silent', 'The wrong plate comes out. The machine does not check which plate it moves.'],
      ['silent', 'The shaker has stopped. The machine tells you only if you ask.'],
      ['error', 'A plate is stuck half-way in the gate.']],
    basis: [['Size', 'published'], ['Shelf, 214 mm above its base', 'published'], ['Position and stand', 'proposal']],
    note: 'The outside shelf adds 176 mm to the depth.' },
  { id: 'cold', group: 'Machines', name: 'Cold store', model: 'Cytomat C425-LiN',
    does: 'Keeps plates cold, from 4 to 25 °C. It is the same machine family as the incubator above it.',
    size: [572, 511, 905], stations: ['Cytomat cold, below'], talk: 'Serial cable (RS-232)',
    faults: [
      ['silent', 'The temperature drifts. The program must ask for it and set its own alarm.'],
      ['silent', 'The wrong plate comes out.'],
      ['error', 'The gate does not close, and cold air is lost.']],
    basis: [['Size', 'published'], ['Shelf, 214 mm above its base', 'published'], ['Position and stand', 'proposal']],
    note: 'The problems listed here come from our report on the incubator, because both use the same commands.' },
  { id: 'freezer', group: 'Machines', name: 'Freezer', model: 'Liconic STX44-DF',
    does: 'Keeps 44 standard plates between -20 and 0 °C and hands them to the arm.',
    size: [485, 541, 1203], stations: ['Freezer STX44-DF'], talk: 'Serial cable (RS-232)',
    faults: [['gap', 'The driver in PyLabRobot reads temperatures below zero wrongly. A fix exists but was not tested on a real machine.']],
    basis: [['Size', 'published'], ['Hand-over height', 'published'], ['Position', 'proposal']],
    note: 'We have no full list of problems for this machine yet. The feet add 20 mm to the height.' },
  { id: 'reader', group: 'Machines', name: 'Picture reader', model: 'Agilent BioTek Cytation 5',
    does: 'Measures light in every well of a plate and takes microscope pictures. ' + (isMain ? 'A tray comes out towards the arm, and the arm serves it directly.' : 'A tray comes out on its right side.'),
    size: [416, 514, 445], ...(isMain ? { stations: ['Cytation 5'] } : { stations: [], seat: 940 }), talk: 'USB for motors and results, USB3 for the camera',
    faults: [
      ['silent', 'Only half of the results arrive. The table has holes, but no error.'],
      ['silent', 'There is no plate on the tray. All answers look normal.'],
      ['error', 'The tray hits something and stops.']],
    basis: [['Size', 'published'], ['Tray height', 'estimate'], [isMain ? 'Position and shelf' : 'Position and table', 'proposal']],
    note: (isMain ? 'It stands above the Tecan reader. ' : 'The robot arm does not serve it. The gripper of the pipetting robot puts plates on its tray: it reaches 97 mm outside its left wall (published). ') + 'Plates may be 25.4 mm high at most, lid included.' },
  { id: 'tecan', group: 'Machines', name: 'Tecan reader', model: 'Tecan Infinite M Plex',
    does: 'Measures absorbance, fluorescence and luminescence. It takes no pictures. The robot arm serves it directly.',
    size: [425, 457, 253], stations: ['Tecan reader'], talk: 'USB cable',
    faults: [
      ['silent', 'The tray is empty. The measuring command does not check it. The program must ask.'],
      ['silent', 'The plate sensor can give an old answer while the tray is out.'],
      ['error', 'The tray does not reach its position.']],
    basis: [['Size', 'published'], ['Tray height and reach', 'assumption'], ['Position and shelf', 'proposal']],
    note: 'Plates: 23 mm high at most, lid included, and 100 g at most. Keep at least 100 mm free behind it. The problems come from the PyLabRobot driver code, not from a real machine.' },
  { id: 'spin', group: 'Machines', name: 'Centrifuge', model: 'HighRes MicroSpin',
    does: 'Spins two plates very fast, so that solid parts go to the bottom of the wells.',
    size: [406, 406, 381], stations: ['MicroSpin'], talk: 'Network cable (TCP, port 1000)',
    faults: [
      ['silent', 'The plate is missing. The machine spins and reports success.'],
      ['none', 'The machine does not notice that the spin has ended. The door stays locked.'],
      ['error', 'The two sides do not weigh the same. It stops early.']],
    basis: [['Size', 'published'], ['Seat, about 245 mm above its base', 'estimate'], ['Position', 'proposal']],
    note: 'Needs compressed air (4.8 to 9.3 bar). The seat height is our estimate from pictures.' },
  { id: 'capper', group: 'Machines', name: 'Tube capper', model: 'Azenta IntelliXcap 96',
    does: 'Unscrews the caps of 96 tubes at once and screws them on again. The tubes stand in one rack.',
    size: [256, 464, 340], stations: ['IntelliXcap 96'], talk: 'Serial cable (RS-232)',
    faults: [
      ['silent', 'The rack was turned, so the caps go back on the wrong tubes.'],
      ['silent', 'A cap is too loose.'],
      ['error', 'One cap stays on. The message does not say which tube.']],
    basis: [['Size', 'published'], ['Tray, 31.5 mm above its base', 'published'], ['Position and shelf', 'proposal']],
    note: 'Not made for frozen tubes.' },
  { id: 'sealer', group: 'Machines', name: 'Plate sealer', model: 'Azenta a4S',
    does: 'Presses a hot block on a film and closes the plate with it. It stands on a shelf in the front left corner and faces right.',
    size: [230, 507, 276], stations: ['Sealer a4S'], talk: 'Serial cable (RS-232), or USB',
    faults: [
      ['silent', 'The seal is open at some wells.'],
      ['silent', 'The program reads an old message: "temperature reached", but the block is cold.'],
      ['none', 'The film roll is empty. The machine shows it only on its own screen.']],
    basis: [['Size', 'published'], ['Tray height', 'estimate'], ['Position and shelf', 'proposal']],
    note: 'Needs no compressed air. The maker asks for 300 mm of free space around it.' },
  { id: 'benchcel', group: 'Machines', name: 'Plate stacker', model: 'Agilent BenchCel 4R',
    does: 'Holds four stacks of plates. It hands plates over at its left or right end.',
    size: [864, 203, 1260], stations: ['BenchCel nest'], talk: 'Network cable (TCP, port 7612)',
    faults: [['gap', 'We have no list of problems for this machine yet.']],
    basis: [['Size, with stacks', 'room plan'], ['Plate spot', 'proposal'], ['Position', 'proposal']],
    note: 'Needs compressed air. Its driver takes plates only, so tip boxes stand on ' + (isMain ? 'the supply shelf.' : 'the storage rack.') },
  { id: 'arm', group: 'Machines', name: 'Robot arm', model: 'Brooks PF400 on a rail',
    does: 'Carries plates between all machines. It rides on a 2.0 m rail on the floor.',
    size: [2381, 206, 105], sizeName: 'Rail', stations: [], reach: true, talk: 'Network cable (TCP, port 10100)',
    faults: [
      ['silent', 'A plate falls on the way. The arm has no plate sensor.'],
      ['silent', 'The rail stops at the wrong machine. The arm still works as normal.'],
      ['error', 'The arm hits something. The error comes only with the next command.']],
    basis: [['Rail and arm size', 'published'], ['Position', 'proposal']],
    note: 'It may carry 0.5 kg. After a fault, do not send "home" while it holds a plate: the gripper opens.' },
  ...(isMain ? [
  { id: 'lowshelf', group: 'Places', name: 'Supply shelf', model: 'Low shelf under the pipetting robot',
    does: 'Holds tips and empty tubes for the pipetting robot. It has six checked spots for the arm.',
    size: [1034, 700, 40], stations: ['tips 2'], talk: 'No link. The program must keep its own list.',
    shelves: [['Left, spots 1 to 3', 'Boxes with pipette tips'], ['Right, spots 1 to 3', 'Empty tubes: racks of 96 tubes with screw caps, for the tube capper']],
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal'], ['What is on the shelf', 'proposal']],
    note: 'The spot tips 1 is tight for the arm: 10 mm of free space.' },
  { id: 'supply', group: 'Places', name: 'Loading rack', model: 'Near the door',
    does: 'A person puts supplies on two loading spots from the door side. The arm takes them from there. A third spot is for filled tubes.',
    size: [680, 700, 2050], stations: ['loading spot 1', 'loading spot 2', 'filled tubes'], talk: 'No link. The program must keep its own list.',
    shelves: [['1060 mm', 'Filled tubes, one spot'], ['620 mm', 'Loading spot 2'], ['400 mm', 'Loading spot 1']],
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: 'The top shelf (1500 mm) is too high for the arm. The boxes on it are drawn as examples.' },
  { id: 'corner', group: 'Places', name: 'Computer corner', model: 'Rack in the back left corner',
    does: 'Holds computers and controls. The arm cannot reach this corner, so no plates stand here.',
    size: [600, 700, 2050], stations: [], talk: 'Not decided',
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: 'The computers are drawn as examples.' }
  ] : [
  { id: 'shelves', group: 'Places', name: 'Storage rack', model: 'Tubes, tips and plates',
    does: 'Four shelves for the arm. Each shelf has three checked spots: 1, 2 and 3, from left to right.',
    size: [680, 700, 2050], stations: ['empty tubes 2', 'tips 2', 'plates 2', 'filled tubes 2'], talk: 'No link. The program must keep its own list.',
    shelves: [['1060 mm', 'Filled tubes: racks of 96 tubes with screw caps'], ['820 mm', 'Plates'], ['580 mm', 'Boxes with pipette tips'], ['340 mm', 'Empty tubes: racks of 96 tubes with screw caps']],
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal'], ['What is on each shelf', 'proposal']],
    note: 'The top shelf (1500 mm) is too high for the arm.' },
  { id: 'supply', group: 'Places', name: 'Supply rack', model: 'Loaded by a person',
    does: 'Holds supplies on the shelves at 400 and 1500 mm. A person loads them from the door side. The arm takes nothing from these shelves. The Tecan reader stands on the shelf between them.',
    size: [680, 700, 2050], stations: [], talk: 'No link',
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: 'The boxes are drawn as examples.' }
  ]),
  { id: 'buffer', group: 'Places', name: 'Buffer shelf', model: 'Under the pipetting robot',
    does: 'Two spots where a plate can wait: buffer 1 and buffer 2.',
    size: [1034, 700, 40], stations: ['buffer 1'], talk: 'No link. The program must keep its own list.',
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: 'Buffer 1 is tight for the arm: 10 mm of free space.' },
  ...[['turnL', 'left', 'On the shelf below the plate sealer', null], ['turnM', 'middle', 'On the shelf under the pipetting robot', null], ['turnR', 'right', 'Next to the plate stacker', [150, 189, 40]]].map(([id, side, model, size]) => ({
    id, group: 'Places', name: `Turning place, ${side}`, model, size, stations: [`turning place, ${side}`], talk: 'No link', faults: [],
    does: 'The arm puts a plate down here and takes it again by the other sides.', basis: size ? [['Size', 'proposal'], ['Position', 'proposal']] : [['Position', 'proposal']],
    note: 'Needed because some machines take the plate by its long sides and others by its short sides. There are three turning places. The program uses the one with the shortest trip.' })),
  { id: 'rescue', group: 'Places', name: 'Rescue place', model: 'Low shelf in the front left corner',
    does: 'An empty spot. The arm can put a plate here when something fails.',
    size: null, stations: ['rescue place, front'], talk: 'No link',
    faults: [], basis: [['Position', 'proposal']], note: '' },
  { id: 'bin', group: 'Places', name: 'Waste bin', model: 'Near the door side',
    does: 'The arm holds a used plate above the bin and lets it fall in. The plate may lie either way round, so no turning is needed.',
    size: [180, 240, 460], stations: ['waste bin'], talk: 'No link. The program must count what goes in.',
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: '' },
  { id: 'chiller', group: 'Supply', name: 'Water chiller', model: 'Under the plate sealer',
    does: 'Sends cold water to the cold store.',
    size: [200, 430, 581], stations: [], talk: 'Not found in our reports',
    faults: [], basis: [['Size', 'published'], ['Position', 'proposal']], note: 'Its hoses are 2 m long.' },
  { id: 'cabinet', group: 'Supply', name: 'Power cabinet', model: 'By the door',
    does: 'Space for the power board and the controls of the room.',
    size: [400, 400, 2000], stations: [], talk: 'Not decided',
    faults: [], basis: [['Size', 'proposal'], ['Position', 'proposal']], note: '' }
];
/* places a person can choose: station name in the data, plain name, part in the picture, name inside a sentence.
   READER in the second version and DECK are no stations of the arm: the pipetting robot's own gripper serves them */
const NEST = 'STARlet nest', SPOT_A = 'pipetting robot, spot A', SPOT_B = 'pipetting robot, spot B', DECK = 'deck', READER = isMain ? 'Cytation 5' : 'reader', TECAN = 'Tecan reader', CAPPER = 'IntelliXcap 96', BIN = 'waste bin';
const three = (k, name, part, inText) => [1, 2, 3].map(i => [`${k} ${i}`, `${name} ${i}`, part, `${inText} (${k} ${i})`]);
const PLACES = [
  ['Cytomat warm, above', 'Incubator', 'warm'], ['Cytomat cold, below', 'Cold store', 'cold'], ['Freezer STX44-DF', 'Freezer', 'freezer'], ['BenchCel nest', 'Plate stacker', 'benchcel'],
  ...(isMain ? [[DECK, 'Pipetting robot', 'starlet', 'the deck of the pipetting robot'], [SPOT_A, 'Spot A (in)', 'starlet', 'spot A of the pipetting robot'], [SPOT_B, 'Spot B (out)', 'starlet', 'spot B of the pipetting robot']] : [[NEST, 'Pipetting robot', 'starlet']]),
  ['MicroSpin', 'Centrifuge', 'spin'], [READER, 'Picture reader', 'reader'], [TECAN, 'Tecan reader', 'tecan'], ['Sealer a4S', 'Plate sealer', 'sealer'], [CAPPER, 'Tube capper', 'capper'],
  ['buffer 1', 'Buffer 1', 'buffer', 'buffer 1'], ['buffer 2', 'Buffer 2', 'buffer', 'buffer 2'],
  ...(isMain ? [...three('tips', 'Tips', 'lowshelf', 'the supply shelf'), ...three('empty tubes', 'Empty tubes', 'lowshelf', 'the supply shelf'), ['loading spot 1', 'Loading spot 1', 'supply', 'loading spot 1'], ['loading spot 2', 'Loading spot 2', 'supply', 'loading spot 2'], ['filled tubes', 'Filled tubes', 'supply', 'the spot for filled tubes']]
    : [['empty tubes', 'Empty tubes'], ['tips', 'Tips'], ['plates', 'Plates'], ['filled tubes', 'Filled tubes']].flatMap(([k, n]) => three(k, n, 'shelves', 'the storage rack'))),
  ['rescue place, front', 'Rescue place', 'rescue'], [BIN, 'Waste bin', 'bin'],
  ...[['left', 'turnL'], ['middle', 'turnM'], ['right', 'turnR']].map(([s, id]) => [`turning place, ${s}`, `Turning place, ${s}`, id, `the ${s} turning place`])
];
const WARM = 'Cytomat warm, above', there = { name: 'Incubator to centrifuge and back', stops: [WARM, 'MicroSpin', WARM] };
const ROUTES = isMain ? [
  there,
  { name: 'Incubator, spot A, spot B, picture reader, waste bin', stops: [WARM, SPOT_A, SPOT_B, READER, BIN] },
  { name: 'Incubator to picture reader and back', stops: [WARM, READER, WARM] },
  { name: 'Empty tubes, capper, pipetting robot, filled tubes', stops: ['empty tubes 2', CAPPER, SPOT_A, SPOT_B, CAPPER, 'filled tubes'] },
  { name: 'Pipetting robot to Tecan reader', stops: [DECK, TECAN] }
] : [
  there,
  { name: 'Incubator to pipetting robot to picture reader', stops: [WARM, NEST, READER] },
  { name: 'Freezer to pipetting robot', stops: ['Freezer STX44-DF', NEST] },
  { name: 'Empty tubes to capper to pipetting robot to storage', stops: ['empty tubes 2', CAPPER, NEST, CAPPER, 'filled tubes 2'] },
  { name: 'Pipetting robot to Tecan reader', stops: [NEST, TECAN] }
];
const HIGHEST = { [READER]: 25.4, [TECAN]: 23 };          // highest plate in mm, lid included
return { MACHINES, PLACES, ROUTES, HIGHEST, NEST, SPOT_A, SPOT_B, DECK, READER, TECAN, CAPPER, BIN, shelfGroup: isMain ? 'Supply shelf and loading rack' : 'Storage rack' };
}
