<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import type { Attraction, DayPlan, TripPlan } from '@/types'

declare global {
  interface Window {
    _AMapSecurityConfig?: {
      securityJsCode: string
    }
  }
}

const router = useRouter()
const mapRef = ref<HTMLElement | null>(null)
const mapInstance = ref<any>(null)
const mapReady = ref(false)
const mapLoading = ref(true)
const mapError = ref('')

const tripPlan = ref<TripPlan | null>(null)
const editMode = ref(false)
const activeSection = ref('overview')
const hideMapOnExport = ref(false)
const exportBusy = ref(false)
const originalPlan = ref<TripPlan | null>(null)

const hasPlan = computed(() => !!tripPlan.value)

const sectionMenus = [
  { key: 'overview', label: '行程概览' },
  { key: 'budget', label: '预算明细' },
  { key: 'map', label: '地图' },
  { key: 'days', label: '每日行程' },
  { key: 'weather', label: '天气' },
]

onMounted(async () => {
  const cachePlan = sessionStorage.getItem('latestTripPlan')
  if (cachePlan) {
    tripPlan.value = JSON.parse(cachePlan) as TripPlan
  }

  if (!tripPlan.value) {
    message.warning('未找到行程数据，请先生成计划')
    router.push({ name: 'home' })
    return
  }

  await nextTick()
  await initMap()
})

const initMap = async () => {
  if (!mapRef.value || !tripPlan.value) return

  const key = import.meta.env.VITE_AMAP_WEB_KEY?.trim()
  const securityJsCode = import.meta.env.VITE_AMAP_SECURITY_JS_CODE?.trim()
  if (!key) {
    mapReady.value = false
    mapLoading.value = false
    mapError.value = 'VITE_AMAP_WEB_KEY 未配置'
    return
  }

  try {
    mapLoading.value = true
    if (securityJsCode) {
      window._AMapSecurityConfig = { securityJsCode }
    }
    const AMap = await AMapLoader.load({ key, version: '2.0' })

    const firstAttraction = tripPlan.value.days?.[0]?.attractions?.[0]
    const center = firstAttraction?.location
      ? [firstAttraction.location.longitude, firstAttraction.location.latitude]
      : [116.397128, 39.916527]

    mapInstance.value = new AMap.Map(mapRef.value, {
      zoom: 11,
      center,
    })

    const positions: [number, number][] = []
    let markerIndex = 1

    tripPlan.value.days.forEach((day: DayPlan) => {
      day.attractions.forEach((attraction: Attraction) => {
        if (!attraction.location) return

        const position: [number, number] = [
          attraction.location.longitude,
          attraction.location.latitude,
        ]
        positions.push(position)

        const marker = new AMap.Marker({
          position,
          title: attraction.name,
          label: {
            content: `${markerIndex}`,
            direction: 'top',
          },
        })
        markerIndex += 1
        mapInstance.value.add(marker)
      })
    })

    if (positions.length) {
      mapInstance.value.setFitView()
      const line = new AMap.Polyline({
        path: positions,
        showDir: true,
        strokeColor: '#0f8f7f',
        strokeWeight: 4,
        strokeOpacity: 0.72,
      })
      mapInstance.value.add(line)
    }

    mapReady.value = true
    mapLoading.value = false
    mapError.value = ''
  } catch (error) {
    console.error(error)
    mapReady.value = false
    mapLoading.value = false
    const maybeObj = error as Record<string, unknown> | undefined
    const details = [
      (error as Error)?.message,
      maybeObj?.info as string | undefined,
      maybeObj?.error as string | undefined,
      maybeObj?.status as string | undefined,
    ]
      .filter(Boolean)
      .join(' | ')
    mapError.value = details || String(error) || '未知错误'
    message.warning('地图加载失败，自动使用文本展示')
  }
}

const scrollToSection = ({ key }: { key: string }) => {
  activeSection.value = key
  const element = document.getElementById(key)
  if (element) {
    element.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

const toggleEditMode = () => {
  if (!tripPlan.value) return
  editMode.value = true
  originalPlan.value = JSON.parse(JSON.stringify(tripPlan.value)) as TripPlan
}

const moveAttraction = (dayIndex: number, attractionIndex: number, direction: 'up' | 'down') => {
  if (!tripPlan.value) return
  const attractions = tripPlan.value.days[dayIndex].attractions
  const newIndex = direction === 'up' ? attractionIndex - 1 : attractionIndex + 1
  if (newIndex >= 0 && newIndex < attractions.length) {
    ;[attractions[attractionIndex], attractions[newIndex]] = [
      attractions[newIndex],
      attractions[attractionIndex],
    ]
  }
}

const deleteAttraction = (dayIndex: number, attractionIndex: number) => {
  if (!tripPlan.value) return
  tripPlan.value.days[dayIndex].attractions.splice(attractionIndex, 1)
}

const saveChanges = async () => {
  if (!tripPlan.value) return
  editMode.value = false
  sessionStorage.setItem('latestTripPlan', JSON.stringify(tripPlan.value))
  message.success('修改已保存')

  if (mapInstance.value) {
    mapInstance.value.destroy()
    mapInstance.value = null
  }
  await nextTick()
  await initMap()
}

const cancelEdit = () => {
  if (originalPlan.value) tripPlan.value = originalPlan.value
  editMode.value = false
}

const waitForPaint = () =>
  new Promise<void>((resolve) => {
    requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
  })

const captureTripPlanCanvas = async () => {
  const element = document.getElementById('trip-plan-content')
  if (!element || !tripPlan.value) return null

  hideMapOnExport.value = true
  exportBusy.value = true
  await nextTick()
  await waitForPaint()

  const width = Math.max(element.scrollWidth, element.clientWidth)
  const height = Math.max(element.scrollHeight, element.clientHeight)

  try {
    return await html2canvas(element, {
      backgroundColor: '#ffffff',
      scale: Math.min(window.devicePixelRatio || 2, 2),
      useCORS: true,
      allowTaint: false,
      logging: false,
      width,
      height,
      windowWidth: Math.max(document.documentElement.clientWidth, width),
      windowHeight: Math.max(document.documentElement.clientHeight, height),
      scrollX: 0,
      scrollY: 0,
      onclone: (doc) => {
        const cloned = doc.getElementById('trip-plan-content')
        cloned?.querySelectorAll('.fade-in-up').forEach((node) => {
          const el = node as HTMLElement
          el.style.animation = 'none'
          el.style.opacity = '1'
          el.style.transform = 'none'
        })
      },
    })
  } finally {
    hideMapOnExport.value = false
    exportBusy.value = false
  }
}

const exportAsImage = async () => {
  if (!tripPlan.value) return
  const canvas = await captureTripPlanCanvas()
  if (!canvas) return

  const link = document.createElement('a')
  link.download = `${tripPlan.value.city}-trip-plan.png`
  link.href = canvas.toDataURL('image/png')
  link.click()
  message.success('图片导出成功')
}

const exportAsPDF = async () => {
  if (!tripPlan.value) return
  const canvas = await captureTripPlanCanvas()
  if (!canvas) return

  const pdf = new jsPDF('p', 'mm', 'a4')
  const imgData = canvas.toDataURL('image/png')
  const pageWidth = pdf.internal.pageSize.getWidth()
  const pageHeight = pdf.internal.pageSize.getHeight()
  const margin = 8
  const imgWidth = pageWidth - margin * 2
  const imgHeight = (canvas.height * imgWidth) / canvas.width
  const usableHeight = pageHeight - margin * 2

  let remainingHeight = imgHeight
  let position = margin

  pdf.addImage(imgData, 'PNG', margin, position, imgWidth, imgHeight)
  remainingHeight -= usableHeight

  while (remainingHeight > 0) {
    pdf.addPage()
    position = margin - (imgHeight - remainingHeight)
    pdf.addImage(imgData, 'PNG', margin, position, imgWidth, imgHeight)
    remainingHeight -= usableHeight
  }

  pdf.save(`${tripPlan.value.city}-trip-plan.pdf`)
  message.success('PDF 导出成功')
}
</script>

<template>
  <div v-if="hasPlan" class="result-page">
    <a-layout class="result-layout">
      <a-layout-sider class="result-sider" :width="220" breakpoint="lg" collapsed-width="0">
        <div class="sider-title">导航</div>
        <a-menu :selectedKeys="[activeSection]" mode="inline" :items="sectionMenus" @click="scrollToSection" />
      </a-layout-sider>

      <a-layout-content class="result-content" id="trip-plan-content">
        <section class="result-header fade-in-up">
          <div>
            <h1>{{ tripPlan?.city }} 旅行计划</h1>
            <p>{{ tripPlan?.start_date }} 至 {{ tripPlan?.end_date }}</p>
          </div>
          <a-space wrap>
            <a-button v-if="!editMode" @click="toggleEditMode">编辑行程</a-button>
            <a-button v-if="editMode" type="primary" @click="saveChanges">保存修改</a-button>
            <a-button v-if="editMode" danger @click="cancelEdit">取消编辑</a-button>
            <a-button :loading="exportBusy" @click="exportAsImage">导出图片</a-button>
            <a-button type="primary" ghost :loading="exportBusy" @click="exportAsPDF">导出 PDF</a-button>
          </a-space>
        </section>

        <section id="overview" class="content-section fade-in-up delayed-1">
          <a-card title="行程概览">
            <a-space wrap>
              <a-tag color="processing">目的地: {{ tripPlan?.city }}</a-tag>
              <a-tag color="success">天数: {{ tripPlan?.days.length }} 天</a-tag>
              <a-tag color="warning">天气: {{ tripPlan?.weather_info.length }} 条</a-tag>
            </a-space>
            <p class="suggestion-text">{{ tripPlan?.overall_suggestions }}</p>
          </a-card>
        </section>

        <section id="budget" class="content-section fade-in-up delayed-2" v-if="tripPlan?.budget">
          <a-card title="预算明细">
            <a-row :gutter="16">
              <a-col :xs="24" :md="6">
                <a-statistic title="景点门票" :value="tripPlan.budget.total_attractions" suffix="元" />
              </a-col>
              <a-col :xs="24" :md="6">
                <a-statistic title="酒店住宿" :value="tripPlan.budget.total_hotels" suffix="元" />
              </a-col>
              <a-col :xs="24" :md="6">
                <a-statistic title="餐饮费用" :value="tripPlan.budget.total_meals" suffix="元" />
              </a-col>
              <a-col :xs="24" :md="6">
                <a-statistic title="交通费用" :value="tripPlan.budget.total_transportation" suffix="元" />
              </a-col>
            </a-row>
            <a-divider />
            <a-statistic title="总费用" :value="tripPlan.budget.total" suffix="元" :value-style="{ color: '#b43e1f' }" />
          </a-card>
        </section>

        <section id="map" class="content-section fade-in-up delayed-2" v-show="!hideMapOnExport">
          <a-card title="地图可视化">
            <div ref="mapRef" class="map-container" v-show="mapReady || mapLoading" />
            <div v-if="!mapReady && !mapLoading" class="map-fallback">
              <p>地图加载失败，已使用文本结果展示。</p>
              <p>如需地图，请在 <code>frontend/.env</code> 设置 <code>VITE_AMAP_WEB_KEY</code>。</p>
              <p v-if="mapError"><strong>错误详情：</strong>{{ mapError }}</p>
            </div>
          </a-card>
        </section>

        <section id="days" class="content-section fade-in-up delayed-3">
          <a-card title="每日行程">
            <a-timeline>
              <a-timeline-item v-for="(day, dayIndex) in tripPlan?.days" :key="`${day.date}-${dayIndex}`">
                <h3>Day {{ day.day_index + 1 }} · {{ day.date }}</h3>
                <p>{{ day.description }}</p>
                <p>
                  <strong>交通:</strong> {{ day.transportation }}
                  <span class="split-dot">·</span>
                  <strong>住宿:</strong> {{ day.accommodation }}
                </p>
                <p v-if="day.hotel"><strong>酒店:</strong> {{ day.hotel.name }} ({{ day.hotel.price_range }})</p>

                <div class="attraction-list">
                  <div v-for="(attraction, index) in day.attractions" :key="`${attraction.name}-${index}`" class="attraction-item">
                    <div>
                      <strong>{{ attraction.name }}</strong>
                      <p>{{ attraction.address }}</p>
                    </div>
                    <a-space v-if="editMode" class="edit-buttons">
                      <a-button size="small" @click="moveAttraction(dayIndex, index, 'up')">上移</a-button>
                      <a-button size="small" @click="moveAttraction(dayIndex, index, 'down')">下移</a-button>
                      <a-button size="small" danger @click="deleteAttraction(dayIndex, index)">删除</a-button>
                    </a-space>
                  </div>
                </div>
              </a-timeline-item>
            </a-timeline>
          </a-card>
        </section>

        <section id="weather" class="content-section fade-in-up delayed-3">
          <a-card title="天气信息">
            <a-row :gutter="12">
              <a-col :xs="24" :md="12" v-for="item in tripPlan?.weather_info" :key="item.date">
                <a-card class="weather-card" size="small">
                  <p><strong>{{ item.date }}</strong></p>
                  <p>白天: {{ item.day_weather }} / {{ item.day_temp }}°C</p>
                  <p>夜间: {{ item.night_weather }} / {{ item.night_temp }}°C</p>
                  <p>风况: {{ item.wind_direction }} {{ item.wind_power }}</p>
                </a-card>
              </a-col>
            </a-row>
          </a-card>
        </section>
      </a-layout-content>
    </a-layout>
  </div>
</template>
