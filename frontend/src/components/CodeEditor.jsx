// Monaco gói sẵn trong bản build (không tải từ CDN), chỉ nạp ngôn ngữ C/C++ và Python.
// Vài dòng tự viết thay cho thư viện bọc React: tạo editor khi gắn, hủy khi gỡ, đồng bộ value/language.
import * as monaco from 'monaco-editor/editor/editor.api'
import 'monaco-editor/languages/definitions/cpp/register'
import 'monaco-editor/languages/definitions/python/register'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import { useEffect, useRef } from 'react'

self.MonacoEnvironment = { getWorker: () => new EditorWorker() }

const MONACO_LANG = { C: 'c', CPP: 'cpp', PYTHON: 'python' }
let themed = false

function defineTheme() {
  if (themed) return
  const css = getComputedStyle(document.documentElement)
  const v = (name) => css.getPropertyValue(name).trim()
  monaco.editor.defineTheme('cham-bai', {
    base: 'vs-dark',
    inherit: true,
    rules: [],
    colors: {
      'editor.background': v('--c-code-bg'),
      'editor.foreground': v('--c-code-text'),
      'editor.lineHighlightBackground': v('--c-code-line'),
      'editorGutter.background': v('--c-code-bg'),
    },
  })
  themed = true
}

export default function CodeEditor({ value, onChange, language, readOnly = false, label = 'Trình soạn mã' }) {
  const host = useRef(null)
  const editor = useRef(null)
  const onChangeRef = useRef(onChange)
  onChangeRef.current = onChange

  useEffect(() => {
    defineTheme()
    const e = monaco.editor.create(host.current, {
      value,
      language: MONACO_LANG[language] || 'plaintext',
      theme: 'cham-bai',
      readOnly,
      automaticLayout: true,
      minimap: { enabled: false },
      fontFamily: getComputedStyle(document.documentElement).getPropertyValue('--font-mono'),
      fontSize: 14,
      lineHeight: 22,
      tabSize: 4,
      scrollBeyondLastLine: false,
      padding: { top: 12 },
      ariaLabel: label,
      tabFocusMode: false,
    })
    e.onDidChangeModelContent(() => onChangeRef.current?.(e.getValue()))
    editor.current = e
    return () => e.dispose()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const e = editor.current
    if (e && value !== e.getValue()) e.setValue(value) // chỉ khi giá trị đổi từ bên ngoài (vd. mở lại bài cũ)
  }, [value])

  useEffect(() => {
    const model = editor.current?.getModel()
    if (model) monaco.editor.setModelLanguage(model, MONACO_LANG[language] || 'plaintext')
  }, [language])

  return <div ref={host} style={{ height: '100%', minHeight: 240 }} />
}
