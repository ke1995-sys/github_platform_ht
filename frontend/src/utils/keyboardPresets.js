export const KEYBOARD_PRESET_GROUPS = [
  {
    key: 'common',
    options: [
      { value: 'Enter', labelKey: 'uiAutomation.testCase.keyboardKeys.enter' },
      { value: 'Tab', labelKey: 'uiAutomation.testCase.keyboardKeys.tab' },
      { value: 'Escape', labelKey: 'uiAutomation.testCase.keyboardKeys.escape' },
      { value: 'Backspace', labelKey: 'uiAutomation.testCase.keyboardKeys.backspace' },
      { value: 'Delete', labelKey: 'uiAutomation.testCase.keyboardKeys.delete' },
      { value: 'Space', labelKey: 'uiAutomation.testCase.keyboardKeys.space' }
    ]
  },
  {
    key: 'navigation',
    options: [
      { value: 'ArrowUp', labelKey: 'uiAutomation.testCase.keyboardKeys.arrowUp' },
      { value: 'ArrowDown', labelKey: 'uiAutomation.testCase.keyboardKeys.arrowDown' },
      { value: 'ArrowLeft', labelKey: 'uiAutomation.testCase.keyboardKeys.arrowLeft' },
      { value: 'ArrowRight', labelKey: 'uiAutomation.testCase.keyboardKeys.arrowRight' },
      { value: 'Home', labelKey: 'uiAutomation.testCase.keyboardKeys.home' },
      { value: 'End', labelKey: 'uiAutomation.testCase.keyboardKeys.end' },
      { value: 'PageUp', labelKey: 'uiAutomation.testCase.keyboardKeys.pageUp' },
      { value: 'PageDown', labelKey: 'uiAutomation.testCase.keyboardKeys.pageDown' }
    ]
  },
  {
    key: 'edit',
    options: [
      { value: 'Control+A', labelKey: 'uiAutomation.testCase.keyboardKeys.selectAll' },
      { value: 'Control+C', labelKey: 'uiAutomation.testCase.keyboardKeys.copy' },
      { value: 'Control+V', labelKey: 'uiAutomation.testCase.keyboardKeys.pasteClipboard' },
      { value: 'Control+X', labelKey: 'uiAutomation.testCase.keyboardKeys.cut' },
      { value: 'Control+Z', labelKey: 'uiAutomation.testCase.keyboardKeys.undo' },
      { value: 'Control+Y', labelKey: 'uiAutomation.testCase.keyboardKeys.redo' },
      { value: 'Control+S', labelKey: 'uiAutomation.testCase.keyboardKeys.save' }
    ]
  },
  {
    key: 'function',
    options: [
      { value: 'F5', labelKey: 'uiAutomation.testCase.keyboardKeys.f5' }
    ]
  }
]

export const KEYBOARD_PRESET_VALUES = KEYBOARD_PRESET_GROUPS.flatMap((group) =>
  group.options.map((option) => option.value)
)
