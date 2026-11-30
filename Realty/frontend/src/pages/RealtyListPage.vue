<template>
<div class="panel panel-form stack">
  <h1>Filter by size</h1>
  <p class="muted">Range input with validation built from reusable components.</p>
  <SFormCalculate />
</div>
</template>

<script setup>
    import { ref, onMounted } from 'vue';
    import SFormCalculate from '@/components/shared/SFormCalculate.vue';

</script>