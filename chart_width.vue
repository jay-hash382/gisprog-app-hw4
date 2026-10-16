<template>
  <div ref="measure" style="width:100%;height:0;"></div>
</template>
<script>
module.exports = {
  mounted() {
    // 回報容器實際寬度，讓 Plotly 重新繪圖，而不是裁切 700px 圖片。
    this.observer = new ResizeObserver(entries => {
      const next = Math.floor(entries[0].contentRect.width);
      if (next > 0 && next !== this.width) this.width = next;
    });
    this.observer.observe(this.$refs.measure);
  },
  beforeUnmount() { if (this.observer) this.observer.disconnect(); },
  beforeDestroy() { if (this.observer) this.observer.disconnect(); }
};
</script>
