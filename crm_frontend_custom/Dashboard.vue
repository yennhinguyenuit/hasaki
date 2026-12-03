<template>
  <div class="flex h-full flex-col overflow-hidden bg-gray-50 text-gray-900 font-sans">
    <!-- TOP HEADER -->
    <header class="flex h-14 shrink-0 items-center justify-between border-b border-gray-200 bg-white px-6">
      <div class="flex items-center gap-4">
        <h1 class="text-base font-semibold tracking-tight text-gray-900">Dashboard</h1>
        
        <!-- Tab Switcher -->
        <div class="inline-flex rounded-lg border border-gray-200 bg-gray-100 p-0.5 text-xs font-medium">
          <button
            @click="activeView = 'cost_analytics'"
            :class="[
              'rounded-md px-3.5 py-1.5 transition-all text-xs font-medium',
              activeView === 'cost_analytics' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-900'
            ]"
          >
            Cost &amp; CLV Analytics
          </button>
          <button
            @click="activeView = 'crm_pipeline'"
            :class="[
              'rounded-md px-3.5 py-1.5 transition-all text-xs font-medium',
              activeView === 'crm_pipeline' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-900'
            ]"
          >
            Sales Pipeline
          </button>
        </div>
      </div>

      <!-- Header Action Buttons -->
      <div class="flex items-center gap-2.5">
        <button
          @click="loadData"
          :disabled="loading"
          class="inline-flex h-8 items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 text-xs font-medium text-gray-700 shadow-sm transition hover:bg-gray-50 active:scale-95 disabled:opacity-50"
        >
          <svg class="h-3.5 w-3.5 text-gray-500" :class="{ 'animate-spin': loading }" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path>
          </svg>
          <span>{{ loading ? 'Refreshing...' : 'Refresh' }}</span>
        </button>
        <button
          @click="exportCSV"
          class="inline-flex h-8 items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-3 text-xs font-medium text-gray-700 shadow-sm transition hover:bg-gray-50 active:scale-95"
        >
          <svg class="h-3.5 w-3.5 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
          </svg>
          Export CSV
        </button>
      </div>
    </header>

    <!-- UNIFIED FILTER BAR -->
    <div v-if="activeView === 'cost_analytics'" class="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-gray-200 bg-white px-6 py-2.5">
      <div class="flex flex-wrap items-center gap-4">
        <!-- Filter 1: Channel -->
        <div class="flex items-center gap-2">
          <label class="text-xs font-medium text-gray-500">Channel</label>
          <div class="relative">
            <select
              v-model="filters.channel"
              @change="loadData"
              class="h-8 appearance-none rounded-lg border border-gray-200 bg-white pl-3 pr-8 text-xs font-medium text-gray-800 shadow-sm transition hover:border-gray-300 focus:border-gray-900 focus:outline-none focus:ring-1 focus:ring-gray-900 cursor-pointer"
            >
              <option value="">All Channels</option>
              <option value="WooCommerce">WooCommerce</option>
              <option value="POS">POS</option>
              <option value="Manual">Manual</option>
            </select>
            <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2.5 text-gray-400">
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path>
              </svg>
            </div>
          </div>
        </div>

        <!-- Filter 2: Payment Status -->
        <div class="flex items-center gap-2">
          <label class="text-xs font-medium text-gray-500">Payment Status</label>
          <div class="relative">
            <select
              v-model="filters.payment_status"
              @change="loadData"
              class="h-8 appearance-none rounded-lg border border-gray-200 bg-white pl-3 pr-8 text-xs font-medium text-gray-800 shadow-sm transition hover:border-gray-300 focus:border-gray-900 focus:outline-none focus:ring-1 focus:ring-gray-900 cursor-pointer"
            >
              <option value="Paid">Paid Only</option>
              <option value="All">All Statuses</option>
            </select>
            <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2.5 text-gray-400">
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path>
              </svg>
            </div>
          </div>
        </div>

        <!-- Filter 3: CLV Horizon -->
        <div class="flex items-center gap-2">
          <label class="text-xs font-medium text-gray-500">CLV Horizon</label>
          <div class="relative">
            <select
              v-model.number="filters.lifetime_months"
              @change="loadData"
              class="h-8 appearance-none rounded-lg border border-gray-200 bg-white pl-3 pr-8 text-xs font-medium text-gray-800 shadow-sm transition hover:border-gray-300 focus:border-gray-900 focus:outline-none focus:ring-1 focus:ring-gray-900 cursor-pointer"
            >
              <option :value="12">12 Months</option>
              <option :value="24">24 Months</option>
              <option :value="36">36 Months</option>
            </select>
            <div class="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-2.5 text-gray-400">
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"></path>
              </svg>
            </div>
          </div>
        </div>

        <!-- Reset Button -->
        <button
          v-if="filters.channel"
          @click="filters.channel = ''; loadData()"
          class="h-8 rounded-lg border border-dashed border-gray-300 px-2.5 text-xs font-medium text-gray-500 transition hover:border-gray-400 hover:text-gray-800"
        >
          Reset Filter
        </button>
      </div>

      <!-- Right Metadata Tag -->
      <div class="flex items-center gap-2 text-[11px] font-medium text-gray-400">
        <span class="inline-flex items-center rounded-md bg-gray-100 px-2 py-0.5 text-gray-600">ABC Costing Model</span>
        <span>•</span>
        <span>Currency: VND</span>
      </div>
    </div>

    <!-- MAIN BODY -->
    <main class="flex-1 overflow-y-auto p-6 space-y-6">
      <!-- VIEW 1: COST & CLV ANALYTICS -->
      <template v-if="activeView === 'cost_analytics'">
        <!-- 5 KPI Cards -->
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow">
            <div class="text-xs font-medium text-gray-500">Total Revenue</div>
            <div class="mt-2 text-2xl font-bold tracking-tight text-gray-900">{{ fmtCompact(data.kpis.total_revenue) }}</div>
            <div class="mt-1 text-[11px] font-medium text-emerald-600">Gross Margin: {{ fmtPct(data.kpis.gross_margin_pct) }}</div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow">
            <div class="text-xs font-medium text-gray-500">Gross Profit</div>
            <div class="mt-2 text-2xl font-bold tracking-tight text-gray-900">{{ fmtCompact(data.kpis.total_gross_profit) }}</div>
            <div class="mt-1 text-[11px] font-medium text-gray-500">COGS: {{ fmtCompact(data.kpis.total_cogs) }}</div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow">
            <div class="text-xs font-medium text-gray-500">Marketing Spend (CAC)</div>
            <div class="mt-2 text-2xl font-bold tracking-tight text-blue-600">{{ fmtCompact(data.kpis.total_marketing) }}</div>
            <div class="mt-1 text-[11px] font-medium text-gray-500">Avg CAC: {{ fmtCompact(data.kpis.avg_cac) }} / cust</div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow">
            <div class="text-xs font-medium text-gray-500">ABC Operations (CTS)</div>
            <div class="mt-2 text-2xl font-bold tracking-tight text-amber-600">{{ fmtCompact(data.kpis.total_abc) }}</div>
            <div class="mt-1 text-[11px] font-medium text-gray-500">Allocated CTS: {{ fmtCompact(data.kpis.total_cts) }}</div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow">
            <div class="text-xs font-medium text-gray-500">Net Profit (After CTS)</div>
            <div class="mt-2 text-2xl font-bold tracking-tight text-emerald-600">{{ fmtCompact(data.kpis.total_net_profit) }}</div>
            <div class="mt-1 text-[11px] font-medium text-gray-500">Net Margin: {{ fmtPct(data.kpis.net_margin_pct) }}</div>
          </div>
        </div>

        <!-- 4 Analytics Charts -->
        <div class="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div class="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 class="text-sm font-semibold tracking-tight text-gray-900">Top 10 Customers: Revenue vs Net Profit vs CTS</h2>
            <p class="mt-0.5 mb-3 text-xs text-gray-400">Profitability after Activity-Based Cost allocation</p>
            <div class="h-64 relative"><canvas ref="customerChartRef"></canvas></div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 class="text-sm font-semibold tracking-tight text-gray-900">ABC Activity Cost Pool Breakdown</h2>
            <p class="mt-0.5 mb-3 text-xs text-gray-400">Operational cost pools distributed by customer touchpoints</p>
            <div class="h-64 relative"><canvas ref="abcChartRef"></canvas></div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 class="text-sm font-semibold tracking-tight text-gray-900">Customer Acquisition Cost (CAC) by Channel</h2>
            <p class="mt-0.5 mb-3 text-xs text-gray-400">Acquisition efficiency per new acquired customer</p>
            <div class="h-64 relative"><canvas ref="cacChartRef"></canvas></div>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
            <h2 class="text-sm font-semibold tracking-tight text-gray-900">Monthly Expenditure Trend</h2>
            <p class="mt-0.5 mb-3 text-xs text-gray-400">Marketing vs Operations cost tracked over time</p>
            <div class="h-64 relative"><canvas ref="trendChartRef"></canvas></div>
          </div>
        </div>

        <!-- Customer Profitability & CLV Table -->
        <div class="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-gray-200 p-4">
            <div class="relative w-72">
              <input
                v-model="searchQuery"
                type="text"
                placeholder="Search customer name..."
                class="h-8 w-full rounded-lg border border-gray-200 pl-8 pr-3 text-xs font-medium text-gray-800 placeholder-gray-400 shadow-sm transition hover:border-gray-300 focus:border-gray-900 focus:outline-none focus:ring-1 focus:ring-gray-900"
              />
              <div class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-2.5 text-gray-400">
                <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path>
                </svg>
              </div>
            </div>
            <span class="text-xs font-medium text-gray-500">Showing {{ filteredCustomers.length }} customers (Click row for 360 profile)</span>
          </div>

          <div class="overflow-x-auto">
            <table class="min-w-full text-left text-xs font-medium">
              <thead class="border-b border-gray-200 bg-gray-50 text-[11px] font-semibold uppercase tracking-wider text-gray-400">
                <tr>
                  <th class="px-4 py-3">Customer</th>
                  <th class="px-4 py-3 text-right">Orders</th>
                  <th class="px-4 py-3 text-right">Revenue</th>
                  <th class="px-4 py-3 text-right">Gross Profit</th>
                  <th class="px-4 py-3 text-right text-amber-700">Cost to Serve (CTS)</th>
                  <th class="px-4 py-3 text-right">CTS %</th>
                  <th class="px-4 py-3 text-right font-bold">Net Profit</th>
                  <th class="px-4 py-3 text-right font-bold text-blue-700">Predicted CLV</th>
                  <th class="px-4 py-3 text-center">Segment</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-100 text-gray-700">
                <tr
                  v-for="r in filteredCustomers"
                  :key="r.customer"
                  @click="selectedCustomer = r"
                  class="cursor-pointer transition-colors hover:bg-gray-50"
                >
                  <td class="px-4 py-2.5 font-semibold text-gray-900">{{ r.customer }}</td>
                  <td class="px-4 py-2.5 text-right">{{ r.orders }}</td>
                  <td class="px-4 py-2.5 text-right">{{ fmtVND(r.revenue) }}</td>
                  <td class="px-4 py-2.5 text-right font-medium text-emerald-700">{{ fmtVND(r.gross_profit) }}</td>
                  <td class="px-4 py-2.5 text-right font-medium text-amber-700">{{ fmtVND(r.cts) }}</td>
                  <td class="px-4 py-2.5 text-right">{{ fmtPct(r.cts_pct) }}</td>
                  <td class="px-4 py-2.5 text-right font-semibold" :class="r.net_profit >= 0 ? 'text-emerald-700' : 'text-red-600'">
                    {{ fmtVND(r.net_profit) }}
                  </td>
                  <td class="px-4 py-2.5 text-right font-semibold text-blue-700">{{ fmtVND(r.clv_pred) }}</td>
                  <td class="px-4 py-2.5 text-center">
                    <span :class="tierClass(r.clv_hist)" class="rounded-md px-2 py-0.5 text-[11px] font-semibold tracking-wide">
                      {{ getTier(r.clv_hist) }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>

      <!-- VIEW 2: SALES PIPELINE -->
      <template v-if="activeView === 'crm_pipeline'">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
            <div class="text-xs font-medium text-gray-500">Total Leads</div>
            <div class="mt-2 text-2xl font-bold text-gray-900">{{ data.crm_stats.leads || 60 }}</div>
            <a href="/crm/leads" class="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline">Manage Leads &rarr;</a>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
            <div class="text-xs font-medium text-gray-500">Active Deals</div>
            <div class="mt-2 text-2xl font-bold text-gray-900">{{ data.crm_stats.deals || 30 }}</div>
            <a href="/crm/deals" class="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline">Open Pipeline &rarr;</a>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
            <div class="text-xs font-medium text-gray-500">Contacts Registered</div>
            <div class="mt-2 text-2xl font-bold text-gray-900">{{ data.crm_stats.contacts || 100 }}</div>
            <a href="/crm/contacts" class="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline">View Contacts &rarr;</a>
          </div>
          <div class="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
            <div class="text-xs font-medium text-gray-500">Pending Tasks</div>
            <div class="mt-2 text-2xl font-bold text-gray-900">{{ data.crm_stats.tasks || 50 }}</div>
            <a href="/crm/tasks" class="mt-2 inline-block text-xs font-medium text-blue-600 hover:underline">View Tasks &rarr;</a>
          </div>
        </div>
      </template>
    </main>

    <!-- CUSTOMER 360 DRAWER -->
    <div v-if="selectedCustomer" class="fixed inset-0 z-50 flex justify-end bg-black/30 backdrop-blur-sm" @click.self="selectedCustomer = null">
      <div class="flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
        <div class="flex items-center justify-between border-b border-gray-200 px-5 py-4">
          <div>
            <div class="text-xs font-medium text-gray-400">Customer 360 Financial Profile</div>
            <h3 class="text-base font-semibold text-gray-900">{{ selectedCustomer.customer }}</h3>
          </div>
          <button @click="selectedCustomer = null" class="text-xl text-gray-400 hover:text-gray-700">&times;</button>
        </div>
        <div class="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
          <div class="grid grid-cols-2 gap-3">
            <div class="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <div class="font-medium text-gray-500">Total Revenue</div>
              <div class="mt-1 text-sm font-bold text-gray-900">{{ fmtVND(selectedCustomer.revenue) }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <div class="font-medium text-gray-500">Net Profit</div>
              <div class="mt-1 text-sm font-bold text-emerald-700">{{ fmtVND(selectedCustomer.net_profit) }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <div class="font-medium text-gray-500">Cost to Serve (CTS)</div>
              <div class="mt-1 text-sm font-bold text-amber-700">{{ fmtVND(selectedCustomer.cts) }}</div>
            </div>
            <div class="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <div class="font-medium text-gray-500">Predicted CLV ({{ filters.lifetime_months }}m)</div>
              <div class="mt-1 text-sm font-bold text-blue-700">{{ fmtVND(selectedCustomer.clv_pred) }}</div>
            </div>
          </div>
          <div class="divide-y divide-gray-100 rounded-lg border border-gray-200 font-medium">
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">Total Orders</span><span class="text-gray-900">{{ selectedCustomer.orders }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">Average Order Value (AOV)</span><span class="text-gray-900">{{ fmtVND(selectedCustomer.aov) }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">COGS</span><span class="text-gray-900">{{ fmtVND(selectedCustomer.cogs) }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">Gross Profit</span><span class="text-emerald-700">{{ fmtVND(selectedCustomer.gross_profit) }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">CTS % of Revenue</span><span class="text-gray-900">{{ fmtPct(selectedCustomer.cts_pct) }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">First Order Date</span><span class="text-gray-900">{{ selectedCustomer.first_order }}</span></div>
            <div class="flex justify-between px-3.5 py-2.5"><span class="text-gray-500">Last Order Date</span><span class="text-gray-900">{{ selectedCustomer.last_order }}</span></div>
          </div>
        </div>
        <div class="border-t border-gray-200 p-4">
          <a :href="'/crm/contacts/' + encodeURIComponent(selectedCustomer.customer)" class="block rounded-lg bg-gray-900 py-2 text-center text-xs font-medium text-white shadow-sm hover:bg-gray-800 transition">
            Open in Frappe CRM Contacts
          </a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'

const activeView = ref('cost_analytics')
const loading = ref(false)
const searchQuery = ref('')
const selectedCustomer = ref(null)

const filters = ref({ channel: '', payment_status: 'Paid', lifetime_months: 12 })
const data = ref({
  kpis: { total_revenue: 0, total_cogs: 0, total_gross_profit: 0, total_marketing: 0, total_abc: 0, total_cts: 0, total_net_profit: 0, avg_cac: 0, gross_margin_pct: 0, net_margin_pct: 0 },
  crm_stats: { leads: 0, deals: 0, contacts: 0, tasks: 0 },
  abc: [], cac: [], customers: [], monthly_trend: []
})

const customerChartRef = ref(null)
const abcChartRef = ref(null)
const cacChartRef = ref(null)
const trendChartRef = ref(null)
const chartInstances = {}

const filteredCustomers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return data.value.customers
  return data.value.customers.filter((c) => String(c.customer || '').toLowerCase().includes(q))
})

function fmtVND(n) { return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(Number(n || 0)) + ' VND' }
function fmtCompact(n) {
  const v = Number(n || 0)
  if (Math.abs(v) >= 1e9) return (v / 1e9).toFixed(2) + 'B VND'
  if (Math.abs(v) >= 1e6) return (v / 1e6).toFixed(1) + 'M VND'
  if (Math.abs(v) >= 1e3) return (v / 1e3).toFixed(0) + 'K VND'
  return fmtVND(v)
}
function fmtPct(n) { return Number(n || 0).toFixed(1) + '%' }
function getTier(clv) {
  const v = Number(clv || 0)
  if (v >= 12000000) return 'VIP'
  if (v >= 6000000) return 'Loyal'
  return 'Standard'
}
function tierClass(clv) {
  const t = getTier(clv)
  if (t === 'VIP') return 'bg-purple-100 text-purple-800'
  if (t === 'Loyal') return 'bg-blue-100 text-blue-800'
  return 'bg-gray-100 text-gray-700'
}

function loadChartJS() {
  return new Promise((resolve) => {
    if (window.Chart) return resolve(window.Chart)
    const script = document.createElement('script')
    script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js'
    script.onload = () => resolve(window.Chart)
    script.onerror = () => resolve(null)
    document.head.appendChild(script)
  })
}

async function renderCharts() {
  if (activeView.value !== 'cost_analytics') return
  const Chart = await loadChartJS()
  if (!Chart) return

  Object.keys(chartInstances).forEach((k) => { if (chartInstances[k]) chartInstances[k].destroy() })

  if (customerChartRef.value) {
    const top10 = data.value.customers.slice(0, 10)
    chartInstances.cust = new Chart(customerChartRef.value, {
      type: 'bar',
      data: {
        labels: top10.map((r) => String(r.customer).slice(0, 12)),
        datasets: [
          { label: 'Revenue', data: top10.map((r) => r.revenue), backgroundColor: '#111827', borderRadius: 4 },
          { label: 'Net Profit', data: top10.map((r) => r.net_profit), backgroundColor: '#10B981', borderRadius: 4 },
          { label: 'Cost to Serve', data: top10.map((r) => r.cts), backgroundColor: '#F59E0B', borderRadius: 4 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11, family: 'Inter, sans-serif' } } } },
        scales: { y: { ticks: { callback: (v) => (v / 1e6).toFixed(0) + 'M', font: { family: 'Inter, sans-serif' } } }, x: { ticks: { font: { family: 'Inter, sans-serif' } } } },
      },
    })
  }

  if (abcChartRef.value && data.value.abc.length) {
    chartInstances.abc = new Chart(abcChartRef.value, {
      type: 'doughnut',
      data: {
        labels: data.value.abc.map((r) => r.activity),
        datasets: [{ data: data.value.abc.map((r) => r.total_cost), backgroundColor: ['#111827', '#2563EB', '#F59E0B', '#10B981', '#8B5CF6', '#EC4899'], borderWidth: 1 }],
      },
      options: { responsive: true, maintainAspectRatio: false, cutout: '62%', plugins: { legend: { position: 'right', labels: { boxWidth: 10, font: { size: 11, family: 'Inter, sans-serif' } } } } },
    })
  }

  if (cacChartRef.value && data.value.cac.length) {
    chartInstances.cac = new Chart(cacChartRef.value, {
      type: 'bar',
      data: {
        labels: data.value.cac.map((r) => r.channel),
        datasets: [{ label: 'CAC (VND / New Customer)', data: data.value.cac.map((r) => r.cac), backgroundColor: '#2563EB', borderRadius: 6 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11, family: 'Inter, sans-serif' } } } },
        scales: { y: { ticks: { callback: (v) => (v / 1e6).toFixed(1) + 'M', font: { family: 'Inter, sans-serif' } } }, x: { ticks: { font: { family: 'Inter, sans-serif' } } } },
      },
    })
  }

  if (trendChartRef.value && data.value.monthly_trend.length) {
    chartInstances.trend = new Chart(trendChartRef.value, {
      type: 'line',
      data: {
        labels: data.value.monthly_trend.map((r) => r.month),
        datasets: [
          { label: 'Marketing Cost', data: data.value.monthly_trend.map((r) => r.Marketing), borderColor: '#2563EB', backgroundColor: 'rgba(37,99,235,0.08)', fill: true, tension: 0.3 },
          { label: 'Operations (ABC)', data: data.value.monthly_trend.map((r) => r.Operations), borderColor: '#F59E0B', backgroundColor: 'rgba(245,158,11,0.08)', fill: true, tension: 0.3 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11, family: 'Inter, sans-serif' } } } },
        scales: { y: { ticks: { callback: (v) => (v / 1e6).toFixed(0) + 'M', font: { family: 'Inter, sans-serif' } } }, x: { ticks: { font: { family: 'Inter, sans-serif' } } } },
      },
    })
  }
}

async function loadData() {
  loading.value = true
  try {
    const q = encodeURIComponent(JSON.stringify(filters.value))
    const res = await fetch(`/api/method/hasaki_reporting.dashboard_api.get_cost_analytics?filters=${q}`, { credentials: 'same-origin' })
    const json = await res.json()
    if (json.message) {
      data.value = json.message
      await nextTick()
      renderCharts()
    }
  } catch (err) {
    console.error('Failed to load analytics:', err)
  } finally {
    loading.value = false
  }
}

function exportCSV() {
  const rows = data.value.customers
  if (!rows || !rows.length) return
  const headers = Object.keys(rows[0])
  const csv = [headers.join(','), ...rows.map((r) => headers.map((h) => JSON.stringify(r[h] ?? '')).join(','))].join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }))
  a.download = 'hasaki_customer_profitability.csv'
  a.click()
}

onMounted(() => { loadData() })
watch(activeView, () => { if (activeView.value === 'cost_analytics') nextTick(() => renderCharts()) })
</script>