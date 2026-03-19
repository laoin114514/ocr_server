<script setup lang="ts">
import axios, { AxiosError } from 'axios'
import { computed, ref } from 'vue'

type AnyRecord = Record<string, unknown>

const apiBase = ref("https://acm.gxu.edu.cn/ocr")
const selectedFile = ref<File | null>(null)
const previewUrl = ref('')
const imageBase64 = ref('')

const loading = ref(false)
const healthLoading = ref(false)
const errorMsg = ref('')
const successMsg = ref('')
const healthInfo = ref<AnyRecord | null>(null)
const resultText = ref('')
const resultJson = ref('')

const hasImage = computed(() => !!selectedFile.value)

function resetMessages() {
  errorMsg.value = ''
  successMsg.value = ''
}

function prettyJson(data: unknown) {
  return JSON.stringify(data, null, 2)
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = reader.result
      if (typeof result === 'string') {
        resolve(result)
      } else {
        reject(new Error('文件读取失败'))
      }
    }
    reader.onerror = () => reject(new Error('文件读取失败'))
    reader.readAsDataURL(file)
  })
}

async function onFileChange(event: Event) {
  resetMessages()
  resultText.value = ''
  resultJson.value = ''

  const target = event.target as HTMLInputElement
  const file = target.files?.[0]

  if (!file) {
    selectedFile.value = null
    previewUrl.value = ''
    imageBase64.value = ''
    return
  }

  selectedFile.value = file
  previewUrl.value = URL.createObjectURL(file)

  try {
    imageBase64.value = await fileToBase64(file)
  } catch (error) {
    imageBase64.value = ''
    errorMsg.value = error instanceof Error ? error.message : '图片转 base64 失败'
  }
}

function extractAxiosError(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string; message?: string }>
    return axiosError.response?.data?.detail || axiosError.response?.data?.message || axiosError.message || fallback
  }

  return error instanceof Error ? error.message : fallback
}

async function callHealth() {
  console.log('请求根目录', apiBase.value)
  resetMessages()
  healthLoading.value = true
  try {
    const { data } = await axios.get(`${apiBase.value}/health`)
    healthInfo.value = data
    successMsg.value = '健康检查成功'
  } catch (error) {
    errorMsg.value = extractAxiosError(error, '健康检查失败')
  } finally {
    healthLoading.value = false
  }
}

async function postByFile(endpoint: string) {
  if (!selectedFile.value) {
    throw new Error('请先选择图片')
  }

  const formData = new FormData()
  formData.append('file', selectedFile.value)

  const { data } = await axios.post(`${apiBase.value}${endpoint}`, formData)
  return data as AnyRecord
}

async function postByBase64(endpoint: string) {
  if (!imageBase64.value) {
    throw new Error('请先选择图片并转换为 base64')
  }

  const { data } = await axios.post(`${apiBase.value}${endpoint}`, {
    image_base64: imageBase64.value,
  })
  return data as AnyRecord
}

function displayResult(data: AnyRecord) {
  resultJson.value = prettyJson(data)

  if (typeof data.result === 'string') {
    resultText.value = data.result
  } else if (typeof data.text === 'string') {
    resultText.value = data.text
  } else if (Array.isArray(data.data)) {
    resultText.value = `识别到 ${data.data.length} 条结果`
  } else {
    resultText.value = '已返回结果，请查看JSON'
  }
}

async function doAction(action: () => Promise<AnyRecord>, actionName: string) {
  resetMessages()
  loading.value = true
  try {
    const data = await action()
    displayResult(data?.data as AnyRecord)
    successMsg.value = `${actionName}成功`
  } catch (error) {
    errorMsg.value = error instanceof Error ? error.message : `${actionName}失败`
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="page">
    <section class="panel">
      <header class="hero">
        <div>
          <h1>OCR 前端测试面板</h1>
          <p class="desc">上传图片后可直接测试后端 OCR 接口，支持文件与 Base64 两种调用方式。</p>
        </div>
        <div class="chips">
          <span class="chip">/health</span>
          <span class="chip">/ocr/classify</span>
          <span class="chip">/ocr/classify_base64</span>
          <span class="chip">/ocr/recognize</span>
          <span class="chip">/ocr/recognize_base64</span>
        </div>
      </header>

      <section class="card">
        <div class="field">
          <label for="apiBase">后端地址</label>
          <input id="apiBase" v-model="apiBase" type="text" placeholder="输入后端地址" />
        </div>

        <div class="field">
          <label for="file">上传图片</label>
          <div class="file-picker">
            <input id="file" class="file-input" type="file" accept="image/*" @change="onFileChange" />
            <label for="file" class="file-btn">选择图片</label>
            <span class="file-name">{{ selectedFile ? selectedFile.name : '未选择文件' }}</span>
          </div>
        </div>

        <div v-if="previewUrl" class="preview-wrap">
          <img :src="previewUrl" alt="预览图" class="preview" />
        </div>
      </section>

      <section class="card">
        <h2>接口操作</h2>
        <div class="actions">
          <button class="btn ghost" :disabled="loading || healthLoading" @click="callHealth">
            {{ healthLoading ? '检查中...' : '健康检查' }}
          </button>
          <button :disabled="loading || !hasImage" @click="doAction(() => postByFile('/ocr/classify'), '验证码文件识别')">
            /ocr/classify
          </button>
          <button :disabled="loading || !hasImage" @click="doAction(() => postByBase64('/ocr/classify_base64'), '验证码Base64识别')">
            /ocr/classify_base64
          </button>
          <button :disabled="loading || !hasImage" @click="doAction(() => postByFile('/ocr/recognize'), '通用OCR文件识别')">
            /ocr/recognize
          </button>
          <button :disabled="loading || !hasImage" @click="doAction(() => postByBase64('/ocr/recognize_base64'), '通用OCRBase64识别')">
            /ocr/recognize_base64
          </button>
        </div>

        <p v-if="loading" class="info">请求处理中...</p>
        <p v-if="errorMsg" class="error">{{ errorMsg }}</p>
        <p v-if="successMsg" class="success">{{ successMsg }}</p>
      </section>

      <section class="result-grid">
        <div v-if="resultText" class="result-box">
          <h3>识别文本</h3>
          <p class="result-text">{{ resultText }}</p>
        </div>

        <div v-if="resultJson" class="result-box">
          <h3>返回 JSON</h3>
          <pre>{{ resultJson }}</pre>
        </div>

        <div v-if="healthInfo" class="result-box">
          <h3>健康检查结果</h3>
          <pre>{{ prettyJson(healthInfo) }}</pre>
        </div>
      </section>
    </section>
  </main>
</template>

<style scoped>
:global(*) {
  box-sizing: border-box;
}

.page {
  min-height: 100vh;
  margin: 0;
  padding: 28px;
  background:
    radial-gradient(circle at 15% 15%, rgba(73, 122, 255, 0.2), transparent 35%),
    radial-gradient(circle at 85% 10%, rgba(109, 82, 255, 0.15), transparent 30%),
    linear-gradient(135deg, #f3f7ff, #eef2ff 48%, #f6f4ff);
  font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  color: #1f2a44;
}

.panel {
  width: min(1080px, 100%);
  margin: 0 auto;
}

.hero {
  margin-bottom: 16px;
  padding: 20px;
  border-radius: 18px;
  border: 1px solid rgba(145, 168, 255, 0.28);
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(8px);
}

h1 {
  margin: 0;
  font-size: 30px;
  font-weight: 800;
  color: #15213b;
}

.desc {
  margin: 10px 0 0;
  color: #5b6781;
}

.chips {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip {
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #364c83;
  background: #edf2ff;
  border: 1px solid #d6e1ff;
}

.card {
  background: #ffffff;
  border-radius: 16px;
  border: 1px solid #e6ecfb;
  box-shadow: 0 10px 30px rgba(42, 64, 112, 0.08);
  padding: 18px;
  margin-bottom: 14px;
}

h2 {
  margin: 0 0 14px;
  font-size: 18px;
}

.field {
  margin-bottom: 12px;
}

label {
  display: inline-block;
  margin-bottom: 6px;
  font-weight: 600;
  color: #2b3856;
}

input[type='text'] {
  width: 100%;
  border: 1px solid #d7e0f4;
  border-radius: 12px;
  padding: 10px 12px;
  font-size: 14px;
  background: #fafcff;
}

input[type='text']:focus {
  outline: none;
  border-color: #6f8cff;
  box-shadow: 0 0 0 3px rgba(111, 140, 255, 0.16);
}

.file-picker {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  border: 1px solid #d7e0f4;
  border-radius: 12px;
  background: #fafcff;
}

.file-input {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
}

.file-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 8px 14px;
  border-radius: 10px;
  background: linear-gradient(135deg, #3c63ff, #6f5bff);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  margin: 0;
}

.file-btn:hover {
  filter: brightness(1.05);
}

.file-name {
  color: #5b6781;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-wrap {
  margin-top: 12px;
}

.preview {
  max-width: 100%;
  max-height: 280px;
  border-radius: 12px;
  border: 1px solid #e4e9f5;
}

.actions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}

button {
  border: none;
  border-radius: 12px;
  background: linear-gradient(135deg, #3c63ff, #6f5bff);
  color: #fff;
  padding: 11px 12px;
  cursor: pointer;
  font-weight: 700;
  transition: transform 0.15s ease, box-shadow 0.2s ease;
}

button:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(60, 99, 255, 0.28);
}

button:disabled {
  background: #aebbea;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.btn.ghost {
  background: #edf2ff;
  color: #304a8b;
  border: 1px solid #cfdbff;
}

.info,
.error,
.success {
  margin: 10px 0 0;
  font-size: 14px;
}

.error {
  color: #d83434;
}

.success {
  color: #1c8f4a;
}

.result-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
}

.result-box {
  padding: 14px;
  border-radius: 12px;
  background: #f8faff;
  border: 1px solid #e3ebfb;
}

h3 {
  margin: 0 0 8px;
  color: #2e3f63;
}

pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
  color: #24314c;
}

.result-text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: #24314c;
}
</style>
