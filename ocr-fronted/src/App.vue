<script setup lang="ts">
import axios, { AxiosError } from 'axios'
import { computed, ref } from 'vue'

type AnyRecord = Record<string, unknown>

const apiBase = ref('http://127.0.0.1:8000')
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
    <section class="card">
      <h1>OCR 前端测试面板</h1>
      <p class="desc">支持以下接口：/health、/ocr/classify、/ocr/classify_base64、/ocr/recognize、/ocr/recognize_base64</p>

      <div class="field">
        <label for="apiBase">后端地址</label>
        <input id="apiBase" v-model="apiBase" type="text" placeholder="http://127.0.0.1:8000" />
      </div>

      <div class="field">
        <label for="file">上传图片</label>
        <input id="file" type="file" accept="image/*" @change="onFileChange" />
      </div>

      <div v-if="previewUrl" class="preview-wrap">
        <img :src="previewUrl" alt="预览图" class="preview" />
      </div>

      <div class="actions">
        <button :disabled="loading || healthLoading" @click="callHealth">{{ healthLoading ? '检查中...' : '健康检查' }}</button>
        <button :disabled="loading || !hasImage" @click="doAction(() => postByFile('/ocr/classify'), '验证码文件识别')">/ocr/classify</button>
        <button :disabled="loading || !hasImage" @click="doAction(() => postByBase64('/ocr/classify_base64'), '验证码Base64识别')">/ocr/classify_base64</button>
        <button :disabled="loading || !hasImage" @click="doAction(() => postByFile('/ocr/recognize'), '通用OCR文件识别')">/ocr/recognize</button>
        <button :disabled="loading || !hasImage" @click="doAction(() => postByBase64('/ocr/recognize_base64'), '通用OCRBase64识别')">/ocr/recognize_base64</button>
      </div>

      <p v-if="loading" class="info">请求处理中...</p>
      <p v-if="errorMsg" class="error">{{ errorMsg }}</p>
      <p v-if="successMsg" class="success">{{ successMsg }}</p>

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
  </main>
</template>

<style scoped>
:global(*) {
  box-sizing: border-box;
}

.page {
  min-height: 100vh;
  margin: 0;
  padding: 24px;
  background: linear-gradient(135deg, #f5f7ff, #edf4ff);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.card {
  width: min(920px, 100%);
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 12px 32px rgba(57, 84, 147, 0.12);
  padding: 24px;
}

h1 {
  margin: 0 0 8px;
  font-size: 28px;
  color: #18233a;
}

.desc {
  margin: 0 0 20px;
  color: #596780;
}

.field {
  margin-bottom: 14px;
}

label {
  display: inline-block;
  margin-bottom: 6px;
  font-weight: 600;
  color: #27344d;
}

input[type='text'],
input[type='file'] {
  width: 100%;
  border: 1px solid #d4dded;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
}

.preview-wrap {
  margin: 14px 0;
}

.preview {
  max-width: 100%;
  max-height: 240px;
  border-radius: 12px;
  border: 1px solid #e4e9f5;
}

.actions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 10px;
  margin: 16px 0;
}

button {
  border: none;
  border-radius: 10px;
  background: #315efb;
  color: #fff;
  padding: 10px 12px;
  cursor: pointer;
  font-weight: 600;
}

button:disabled {
  background: #9eb1ee;
  cursor: not-allowed;
}

.info,
.error,
.success {
  margin: 8px 0;
  font-size: 14px;
}

.error {
  color: #d83434;
}

.success {
  color: #1f8b4c;
}

.result-box {
  margin-top: 14px;
  padding: 14px;
  border-radius: 10px;
  background: #f8faff;
  border: 1px solid #e4ecfb;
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
