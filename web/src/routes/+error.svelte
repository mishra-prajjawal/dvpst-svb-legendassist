<script>
  import { page } from "$app/state";
  import "../style.css";
</script>

<main class="rail">
  <section class="form panel">
    <h1>{page.status}</h1>
    <p>{page.error?.message}</p>
    <a class="link" href="/">Return to FoodConnect</a>
  </section>
</main>
