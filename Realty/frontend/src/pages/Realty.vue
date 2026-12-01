


<template>
  <div class="page-head">
    <div>
      <h1>Find your next home</h1>
      <p class="muted">Listings rendered with Vue components.</p>
    </div>
  </div>

  <p v-if="!isLoaded" class="muted">Loading...</p>
  <div v-else class="listing-grid">
    <SCard
      v-for="item in realty"
      :key="item.id"
      :title="item.title"
      :base-price="item.price"
      :city="item.city"
      :address="item.address"
      :image="item.image"
      :status="item.effective_status"
      :status-label="item.status_label"
    />
    <div v-if="realty.length === 0" class="empty-state">No listings yet. Check back soon.</div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import SCard from '@/components/shared/SCard.vue';

const realty = ref([])
const isLoaded = ref(false)

async function getRealtyData () {
  isLoaded.value = false;

  try {
    const response = await fetch('/api/realty/');
    if (!response.ok) throw new Error('API error');

    realty.value = await response.json();
  } catch (e) {
    console.error(e);
  }

  isLoaded.value = true;
}

onMounted(() => {
  getRealtyData();
});


</script>

<style>
.aaa {
  display: none;
}

.aaa1 {
  visibility: hidden;
}
</style>
