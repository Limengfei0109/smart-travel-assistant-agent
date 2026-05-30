<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import { generateTripPlan } from '@/services/api'
import type { TripPlanRequest } from '@/types'

const router = useRouter()
const loading = ref(false)
const loadingProgress = ref(0)
const loadingStatus = ref('')

const preferenceOptions = [
  { label: '历史文化', value: '历史文化' },
  { label: '自然风光', value: '自然风光' },
  { label: '城市漫步', value: '城市漫步' },
  { label: '美食探店', value: '美食' },
  { label: '亲子游玩', value: '亲子' },
  { label: '摄影打卡', value: '摄影' },
  { label: '购物休闲', value: '购物' },
  { label: '博物馆', value: '博物馆' },
]

const selectedPreferences = ref<string[]>(['历史文化'])

const formData = ref<TripPlanRequest>({
  city: '',
  start_date: '',
  end_date: '',
  days: 3,
  preferences: selectedPreferences.value.join(','),
  budget: '中等',
  transportation: '公共交通',
  accommodation: '经济型酒店',
})

watch(selectedPreferences, (values) => {
  formData.value.preferences = values.join(',')
})

watch(
  () => [formData.value.start_date, formData.value.end_date],
  ([start, end]) => {
    if (!start || !end) return
    const startDate = new Date(start)
    const endDate = new Date(end)
    const diff = Math.round((endDate.getTime() - startDate.getTime()) / (24 * 3600 * 1000)) + 1
    if (diff > 0) formData.value.days = diff
  },
)

const handleSubmit = async () => {
  if (!selectedPreferences.value.length) {
    message.warning('请至少选择一个偏好')
    return
  }

  loading.value = true
  loadingProgress.value = 0

  const progressInterval = setInterval(() => {
    if (loadingProgress.value < 90) {
      loadingProgress.value += 10
      if (loadingProgress.value <= 30) loadingStatus.value = '正在搜索景点...'
      else if (loadingProgress.value <= 50) loadingStatus.value = '正在查询天气...'
      else if (loadingProgress.value <= 70) loadingStatus.value = '正在推荐酒店...'
      else loadingStatus.value = '正在生成行程计划...'
    }
  }, 500)

  try {
    const response = await generateTripPlan(formData.value)
    clearInterval(progressInterval)
    loadingProgress.value = 100
    loadingStatus.value = '完成'

    sessionStorage.setItem('latestTripPlan', JSON.stringify(response))
    router.push({ name: 'result' })
  } catch (error) {
    clearInterval(progressInterval)
    console.error(error)
    message.error('生成计划失败，请重试')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="home-page">
    <div class="hero-banner fade-in-up">
      <p class="hero-kicker">AI Trip Planning</p>
      <h1>智能旅行助手</h1>
      <p>输入城市、日期和偏好，系统自动生成可执行的多日行程。</p>
    </div>

    <a-card class="planner-card fade-in-up delayed-1">
      <a-form layout="vertical" :model="formData" @finish="handleSubmit">
        <a-row :gutter="18">
          <a-col :xs="24" :md="12">
            <a-form-item label="目的地城市" name="city" :rules="[{ required: true, message: '请输入目的地城市' }]">
              <a-input v-model:value="formData.city" placeholder="如：北京" size="large" />
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="12">
            <a-form-item label="偏好（可多选）" name="preferences" :rules="[{ required: true, message: '请选择至少一个偏好' }]">
              <a-select
                v-model:value="selectedPreferences"
                mode="tags"
                :options="preferenceOptions"
                :max-tag-count="3"
                placeholder="请选择偏好，可输入自定义标签"
                size="large"
              />
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="开始日期" name="start_date" :rules="[{ required: true, message: '请选择开始日期' }]">
              <a-input v-model:value="formData.start_date" type="date" size="large" />
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="结束日期" name="end_date" :rules="[{ required: true, message: '请选择结束日期' }]">
              <a-input v-model:value="formData.end_date" type="date" size="large" />
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="旅行天数" name="days">
              <a-input-number v-model:value="formData.days" :min="1" :max="30" size="large" style="width: 100%" />
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="预算" name="budget">
              <a-select v-model:value="formData.budget" size="large">
                <a-select-option value="经济">经济</a-select-option>
                <a-select-option value="中等">中等</a-select-option>
                <a-select-option value="高端">高端</a-select-option>
              </a-select>
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="交通方式" name="transportation">
              <a-select v-model:value="formData.transportation" size="large">
                <a-select-option value="公共交通">公共交通</a-select-option>
                <a-select-option value="地铁">地铁</a-select-option>
                <a-select-option value="打车">打车</a-select-option>
                <a-select-option value="租车">租车</a-select-option>
              </a-select>
            </a-form-item>
          </a-col>

          <a-col :xs="24" :md="8">
            <a-form-item label="住宿类型" name="accommodation">
              <a-select v-model:value="formData.accommodation" size="large">
                <a-select-option value="经济型酒店">经济型酒店</a-select-option>
                <a-select-option value="舒适型酒店">舒适型酒店</a-select-option>
                <a-select-option value="豪华型酒店">豪华型酒店</a-select-option>
              </a-select>
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item>
          <a-space>
            <a-button type="primary" html-type="submit" size="large" :loading="loading">开始规划</a-button>
            <a-button html-type="reset" size="large">重置</a-button>
          </a-space>
        </a-form-item>

        <a-form-item v-if="loading">
          <a-progress :percent="loadingProgress" status="active" />
          <p class="loading-text">{{ loadingStatus }}</p>
        </a-form-item>
      </a-form>
    </a-card>
  </div>
</template>
