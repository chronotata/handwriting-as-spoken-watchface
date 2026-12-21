// What does Clay show on flint? Three things to look at:
//   1. the colour pickers: a two-swatch black/white grid, or the full 64?
//   2. the toggle marked BW should be visible on flint and diorite
//   3. the toggle marked COLOUR should be hidden on both
module.exports = [
  { type: 'heading', defaultValue: 'Flint palette test' },
  { type: 'color', messageKey: 'PaperColor', defaultValue: '000000',
    label: 'Paper' },
  { type: 'color', messageKey: 'InkColor', defaultValue: 'FFFFFF',
    label: 'Ink' },
  { type: 'toggle', messageKey: 'BwOnly', capabilities: ['BW'],
    label: 'BW: you should SEE this on flint', defaultValue: false },
  { type: 'toggle', messageKey: 'ColourOnly', capabilities: ['COLOR'],
    label: 'COLOUR: you should NOT see this on flint', defaultValue: false },
  { type: 'submit', defaultValue: 'Save' }
];
