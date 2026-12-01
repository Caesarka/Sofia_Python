<template>
    <article class="listing-card" :class="{ 'is-sold': status === 'sold' }" data-xx='myCardDiv'>
        <div class="listing-media">
            <img :src="image || defaultImage" :alt="title" @error="onImageError">
            <span v-if="city" class="listing-badge">{{ city }}</span>
            <span v-if="status && status !== 'active'" class="listing-status" :class="`status-${status}`">
                {{ statusLabel || status }}
            </span>
        </div>
        <div class="listing-body">
            <div>
                <span :class="priceClass">{{ formatPrice(basePrice * discount) }}</span>
                <span class="price--old" v-if="discount !== 1">{{ formatPrice(basePrice) }}</span>
            </div>
            <div class="listing-title">{{ title }}</div>
            <div class="listing-meta" v-if="address || city">
                {{ [address, city].filter(Boolean).join(', ') }}
            </div>
        </div>
    </article>
</template>

<script setup>
import { computed } from 'vue';

const defaultImage = '/assets/default.jpg';

const props2 = defineProps({
    title: {
        default: "title",
    },
    basePrice: {
        default: 100,
    },
    discount: {
        type: Number,
        default: 1
    },
    city: {
        type: String,
        default: ""
    },
    address: {
        type: String,
        default: ""
    },
    image: {
        type: String,
        default: ""
    },
    // effective status from the API: active, on_hold, sold, ...
    status: {
        type: String,
        default: "active"
    },
    statusLabel: {
        type: String,
        default: ""
    }
});

const priceClass = computed(() => {
    if (props2.discount !== 1) {
        return "listing-price price--discount"
    }
    return "listing-price"
})

const priceFormat = new Intl.NumberFormat('en-CA', {
    style: 'currency', currency: 'CAD', maximumFractionDigits: 0
});

function formatPrice(value) {
    return priceFormat.format(Number(value) || 0);
}

function onImageError(event) {
    // Fall back to the default photo once, so a broken URL never shows an empty box.
    if (!event.target.src.endsWith(defaultImage)) {
        event.target.src = defaultImage;
    }
}

</script>

<style scoped>
.price--old {
    margin-left: 8px;
    color: var(--muted);
    text-decoration: line-through;
    font-size: 0.95rem;
}

.price--discount {
    color: var(--danger);
}
</style>
