<template>
  <div ref="measure" style="width:100%;height:0;"></div>
</template>
<script>
module.exports = {
  mounted() {
    // 回報容器實際寬度，讓 Plotly 重新繪圖，而不是裁切 700px 圖片。
    this.observer = new ResizeObserver(entries => {
      const next = Math.floor(entries[0].contentRect.width);
      if (next > 0 && next !== this.width) {
        this.width = next;
        // 欄位換行發生在視窗 resize 之後；再通知 Leaflet 量測最終容器尺寸。
        requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
      }
    });
    this.observer.observe(this.$refs.measure);
  },
  beforeUnmount() { if (this.observer) this.observer.disconnect(); },
  beforeDestroy() { if (this.observer) this.observer.disconnect(); }
};
</script>
