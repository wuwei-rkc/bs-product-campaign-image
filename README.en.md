# Product Campaign Image Studio

[简体中文](README.md) · **English**

[Download v5.0.0 ZIP](https://github.com/wuwei-rkc/bs-product-campaign-image/releases/download/v5.0.0/bs-product-campaign-image-5.0.0-cn.zip) · [Skill instructions in Chinese](SKILL.md)

Plan a set of product images from a real photo, or review existing artwork against the original. Give each image a distinct purpose while keeping product details consistent.

## Plan four images for a travel mug

> Keep the lid structure and front logo visible in my reference. Plan four square images and list any extra photos you need. Give me the plan only.

| Shot | Buyer question | Check before delivery |
| --- | --- | --- |
| Plain background | What shape and color is it? | Compare the silhouette, lid and logo with the original |
| Desk scene | How does it look in everyday use? | Check contact shadows and the base of the mug |
| Lid close-up | How does it open? | Request a detail photo if the mechanism is hidden |
| Dimensions | Will it fit my space? | Use measured height and diameter |

## What you can do

- Plan hero images, lifestyle shots, detail panels and posters with distinct compositions.
- Separate fixed product details from backgrounds and props. Identify features that need another reference.
- Recompose a design for square and portrait placements while preserving product proportions.
- Review images by filename for geometry, support, lighting, labels and repeated compositions.

## Tools, privacy and cost

Planning works with a compatible visual assistant. Editing requires a host that accepts a reference image and an authorized image tool. If only text-to-image is available, the skill can provide editing prompts. Model usage may incur charges and send images to your provider. Remove sensitive information before sharing.

For exact logo preservation, ask for a protected source layer and use a host with masking or compositing. Verify product claims and dimensions before publication.

## Optional local check

From the extracted folder, run `python -B scripts/selftest.py` with Python 3.10 or newer. A status of `ok` means the eight offline planning checks passed. Pillow is optional for image inspection. The self-test does not generate images. See the [local interface guide](references/interface.md) in Chinese.

## Installation

1. Download the ZIP above and import it into an app that supports Agent Skills.
2. For manual installation, extract the files into a folder named `bs-product-campaign-image` with `SKILL.md` directly inside it.
3. Start a new conversation, select the skill and try the example above. The bundled instructions are in Chinese.
