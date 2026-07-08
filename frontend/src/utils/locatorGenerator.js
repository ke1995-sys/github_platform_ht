/**
 * 从 HTML 源码片段生成 UI 自动化定位表达式
 */

const UTILITY_CLASS_PREFIXES = ['el-', 'ant-', 'van-', 'is-', 'has-', 'ng-']

function escapeXPathLiteral(value) {
  if (!value.includes('"')) {
    return `"${value}"`
  }
  if (!value.includes("'")) {
    return `'${value}'`
  }
  return `concat('${value.split("'").join("', \"'\", '")}')`
}

function escapeCssAttr(value) {
  return value.replace(/\\/g, '\\\\').replace(/"/g, '\\"')
}

function isDynamicId(id) {
  return /\d{5,}/.test(id)
}

function parseHtmlSnippet(html) {
  const trimmed = (html || '').trim()
  if (!trimmed) {
    return { element: null, error: 'empty' }
  }

  const parser = new DOMParser()
  const doc = parser.parseFromString(trimmed, 'text/html')
  const parserError = doc.querySelector('parsererror')
  if (parserError) {
    return { element: null, error: 'invalid' }
  }

  let element = doc.body.firstElementChild
  while (element && ['html', 'head', 'body'].includes(element.tagName.toLowerCase())) {
    element = element.firstElementChild
  }

  if (!element) {
    return { element: null, error: 'noElement' }
  }

  return { element, error: null }
}

function buildCssPath(el) {
  if (!el || el.nodeType !== 1) return ''

  const parts = []
  let current = el

  while (current && current.nodeType === 1 && current.tagName.toLowerCase() !== 'html') {
    let part = current.tagName.toLowerCase()

    if (current.id && !isDynamicId(current.id)) {
      parts.unshift(`#${current.id}`)
      break
    }

    const parent = current.parentElement
    if (parent) {
      const siblings = Array.from(parent.children).filter((c) => c.tagName === current.tagName)
      if (siblings.length > 1) {
        const index = siblings.indexOf(current) + 1
        part += `:nth-of-type(${index})`
      }
    }

    parts.unshift(part)
    current = parent
  }

  return parts.join(' > ')
}

function buildSmartCss(el) {
  if (!el || el.nodeType !== 1) return ''

  const tag = el.tagName.toLowerCase()

  if (el.id && !isDynamicId(el.id)) {
    return `#${el.id}`
  }

  const testId = el.getAttribute('data-testid')
  if (testId) {
    return `[data-testid="${escapeCssAttr(testId)}"]`
  }

  const aria = el.getAttribute('aria-label')
  if (aria) {
    return `[aria-label="${escapeCssAttr(aria)}"]`
  }

  const title = el.getAttribute('title')
  if (title) {
    return `${tag}[title="${escapeCssAttr(title)}"]`
  }

  const name = el.getAttribute('name')
  if (name) {
    return `${tag}[name="${escapeCssAttr(name)}"]`
  }

  const placeholder = el.getAttribute('placeholder')
  if (placeholder && (tag === 'input' || tag === 'textarea')) {
    return `${tag}[placeholder="${escapeCssAttr(placeholder)}"]`
  }

  const classes = Array.from(el.classList || []).filter((cls) => {
    if (!cls || cls.length <= 2) return false
    return !UTILITY_CLASS_PREFIXES.some((prefix) => cls.startsWith(prefix))
  })

  if (classes.length > 0) {
    const classSelector = classes.map((cls) => `.${CSS.escape(cls)}`).join('')
    return `${tag}${classSelector}`
  }

  return buildCssPath(el)
}

function getElementText(el) {
  return (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim()
}

function getAssociatedLabel(el) {
  const id = el.getAttribute('id')
  if (id) {
    const label = el.ownerDocument.querySelector(`label[for="${CSS.escape(id)}"]`)
    if (label) {
      return getElementText(label)
    }
  }

  const formItem = el.closest('.el-form-item, .ant-form-item, [class*="form-item"]')
  if (formItem) {
    const labelEl = formItem.querySelector('label')
    if (labelEl) {
      return getElementText(labelEl)
    }
  }

  return ''
}

function inferRole(el) {
  const explicit = el.getAttribute('role')
  if (explicit) return explicit

  const tag = el.tagName.toLowerCase()
  if (tag === 'button') return 'button'
  if (tag === 'a') return 'link'
  if (tag === 'select') return 'combobox'
  if (tag === 'textarea') return 'textbox'
  if (tag === 'input') {
    const type = (el.getAttribute('type') || 'text').toLowerCase()
    if (type === 'checkbox') return 'checkbox'
    if (type === 'radio') return 'radio'
    if (type === 'button' || type === 'submit' || type === 'reset') return 'button'
    return 'textbox'
  }

  return tag
}

function pickClassName(el) {
  const classes = Array.from(el.classList || []).filter((cls) => {
    if (!cls || cls.length <= 2) return false
    return !UTILITY_CLASS_PREFIXES.some((prefix) => cls.startsWith(prefix))
  })

  if (classes.length > 0) {
    return classes[0]
  }

  return Array.from(el.classList || [])[0] || ''
}

function buildXPath(el) {
  if (!el || el.nodeType !== 1) return ''

  const tag = el.tagName.toLowerCase()

  if (el.id && !isDynamicId(el.id)) {
    return `//*[@id="${el.id}"]`
  }

  const testId = el.getAttribute('data-testid')
  if (testId) {
    return `//*[@data-testid=${escapeXPathLiteral(testId)}]`
  }

  const name = el.getAttribute('name')
  if (name) {
    return `//${tag}[@name=${escapeXPathLiteral(name)}]`
  }

  const placeholder = el.getAttribute('placeholder')
  if (placeholder && (tag === 'input' || tag === 'textarea')) {
    return `//${tag}[@placeholder=${escapeXPathLiteral(placeholder)}]`
  }

  const labelText = getAssociatedLabel(el)
  if (labelText && labelText.length <= 30 && (tag === 'input' || tag === 'textarea')) {
    const lit = escapeXPathLiteral(labelText)
    return `//*[self::label or self::span][normalize-space()=${lit}]/following::input[1] | //*[self::label or self::span][normalize-space()=${lit}]/ancestor::*[contains(@class,"form-item")][1]//input[1]`
  }

  const text = getElementText(el)
  const buttonEl = tag === 'button' ? el : el.closest('button')
  if (buttonEl && text && text.length <= 30) {
    const lit = escapeXPathLiteral(text)
    return `//button[.//span[normalize-space()=${lit}] or normalize-space()=${lit}]`
  }

  if (tag === 'a' && text && text.length <= 30) {
    return `//a[normalize-space()=${escapeXPathLiteral(text)}]`
  }

  const title = el.getAttribute('title')
  if (title) {
    return `//${tag}[@title=${escapeXPathLiteral(title)}]`
  }

  const className = pickClassName(el)
  if (className) {
    return `//${tag}[contains(@class, ${escapeXPathLiteral(className)})]`
  }

  return `//${tag}`
}

function normalizeStrategyName(strategyName) {
  return (strategyName || '').trim().toLowerCase()
}

/**
 * 根据 HTML 片段和定位策略生成定位表达式
 * @param {string} html - HTML 源码片段
 * @param {string} strategyName - 定位策略名称，如 CSS / XPath / ID
 * @returns {{ value: string, error: string|null, warning: string|null }}
 */
export function generateLocatorFromHtml(html, strategyName) {
  const { element, error } = parseHtmlSnippet(html)
  if (error === 'empty') {
    return { value: '', error: 'empty', warning: null }
  }
  if (error === 'invalid') {
    return { value: '', error: 'invalid', warning: null }
  }
  if (error === 'noElement') {
    return { value: '', error: 'noElement', warning: null }
  }

  const strategy = normalizeStrategyName(strategyName)

  switch (strategy) {
    case 'id': {
      const id = element.id
      if (!id) {
        return { value: '', error: 'missingId', warning: null }
      }
      if (isDynamicId(id)) {
        return { value: id, error: null, warning: 'dynamicId' }
      }
      return { value: id, error: null, warning: null }
    }
    case 'css':
    case 'css selector':
      return { value: buildSmartCss(element), error: null, warning: null }
    case 'xpath':
      return { value: buildXPath(element), error: null, warning: null }
    case 'name': {
      const name = element.getAttribute('name')
      if (!name) {
        return { value: '', error: 'missingName', warning: null }
      }
      return { value: name, error: null, warning: null }
    }
    case 'class': {
      const className = pickClassName(element)
      if (!className) {
        return { value: '', error: 'missingClass', warning: null }
      }
      return { value: className, error: null, warning: null }
    }
    case 'tag':
    case 'tag name':
      return { value: element.tagName.toLowerCase(), error: null, warning: null }
    case 'text': {
      const text = getElementText(element)
      if (!text) {
        return { value: '', error: 'missingText', warning: null }
      }
      if (text.length > 80) {
        return { value: text.slice(0, 80), error: null, warning: 'longText' }
      }
      return { value: text, error: null, warning: null }
    }
    case 'placeholder': {
      const placeholder = element.getAttribute('placeholder')
      if (!placeholder) {
        return { value: '', error: 'missingPlaceholder', warning: null }
      }
      return { value: placeholder, error: null, warning: null }
    }
    case 'role':
      return { value: inferRole(element), error: null, warning: null }
    case 'label': {
      const label = getAssociatedLabel(element)
      if (!label) {
        return { value: '', error: 'missingLabel', warning: null }
      }
      return { value: label, error: null, warning: null }
    }
    case 'title': {
      const title = element.getAttribute('title')
      if (!title) {
        return { value: '', error: 'missingTitle', warning: null }
      }
      return { value: title, error: null, warning: null }
    }
    case 'test-id':
    case 'testid':
    case 'data-testid': {
      const testId = element.getAttribute('data-testid')
      if (!testId) {
        return { value: '', error: 'missingTestId', warning: null }
      }
      return { value: testId, error: null, warning: null }
    }
    default:
      return { value: buildSmartCss(element), error: null, warning: 'unknownStrategy' }
  }
}
