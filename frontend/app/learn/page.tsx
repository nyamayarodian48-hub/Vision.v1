export default function LearnPage() {
  return (
    <article className="prose-none mx-auto max-w-2xl space-y-8">
      <h1 className="text-3xl font-semibold tracking-tight">Education hub</h1>
      <p className="text-ink/75">
        Themes below follow published disparities research, including Gupta, Sharma, and
        Robinson (skin cancer in people of color; PMC5454668). This is general education, not
        personal medical advice.
      </p>
      <section className="rounded-2xl bg-paper p-5 ring-1 ring-sand">
        <h2 className="text-xl font-semibold">The melanin immunity myth</h2>
        <p className="mt-2 text-ink/80">
          Eumelanin reduces ultraviolet damage compared with very light skin, which is why
          incidence is lower. It does not block all UV, and it does not protect against
          subtypes that arise on palms, soles, nails, and mucosa. Assuming “we don’t get skin
          cancer” delays care until disease is advanced and harder to treat.
        </p>
      </section>
      <section className="rounded-2xl bg-paper p-5 ring-1 ring-sand">
        <h2 className="text-xl font-semibold">UV and non-UV risk</h2>
        <p className="mt-2 text-ink/80">
          Sun and tanning beds still matter — especially for the face, ears, and scalp with
          thinning hair. Non-UV factors and acral sites matter too: trauma-prone feet,
          chronic scars, and unexplained nail pigment deserve the same attention as a mole on
          a pale arm would in a typical campaign photo.
        </p>
      </section>
      <section className="rounded-2xl bg-paper p-5 ring-1 ring-sand">
        <h2 className="text-xl font-semibold">Photo-protection for darker skin</h2>
        <p className="mt-2 text-ink/80">
          Daily broad-spectrum sunscreen, shade, and clothing remain useful. Look for
          formulations that sit well on deep tones. Pair that with monthly self-exams of
          hidden sites, not only the areas that tan.
        </p>
      </section>
      <section className="rounded-2xl bg-paper p-5 ring-1 ring-sand">
        <h2 className="text-xl font-semibold">Why tools miss us</h2>
        <p className="mt-2 text-ink/80">
          Training images and clinical heuristics were built mostly on lighter skin. Borders
          and color variegation are harder to see against deep pigment. Vision.AI’s live
          scanner is an EfficientNet trained on HAM10000 / Africa EHR{" "}
          <a
            className="underline"
            href="https://huggingface.co/datasets/electricsheepafrica/Africa-skin-cancer-images-EHR"
          >
            dermoscopy
          </a>{" "}
          plus Fitzpatrick17k clinical photos of darker skin. Africa EHR phototype tags are
          provisional, and Fitzpatrick17k labels are atlas labels. Phone photos are out of
          distribution. This is screening, not a diagnosis.
        </p>
      </section>
    </article>
  );
}
