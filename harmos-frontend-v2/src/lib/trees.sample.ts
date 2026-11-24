// SAMPLE FIXTURE — generated 2026-11-15 by harmos-backend lib.epoch from the labels
// "SAMPLE receipt 1..8". Rendered ONLY when /v1/trees is unreachable, and always
// badged SAMPLE (lib/provenance.ts). Internally consistent so the client-side verify
// can be exercised; it commits to nothing real.
import type { TreesPayload, ReceiptProof } from "./trees";
export const SAMPLE_TREES: TreesPayload = {
 "as_of": "2026-11-15T00:00:00+00:00",
 "epoch_day": 20261113,
 "days_with_receipts": [
  20261112,
  20261113
 ],
 "wire": {
  "version": "v1",
  "hash": "sha512",
  "leaf_prefix_hex": "00",
  "node_prefix_hex": "01",
  "day_tree": "sorted set (D149); no consistency proof",
  "checkpoint_domain": "harmos/epoch/checkpoint/v1\\0",
  "frozen": false,
  "v2": "D-3 per-tree tags and D140 SHA-512 are wire v2; not implemented. v1 is what scripts/anchor_epoch.py commits."
 },
 "day": {
  "available": true,
  "epoch_day": 20261113,
  "size": 5,
  "root": "e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2",
  "truncated": false,
  "anchor": null,
  "leaves": [
   {
    "index": 0,
    "digest": "0f0c594e6b6371f6c438c9eab5e96ca8ad5aad97ff08e91b12daa0cebbd169760f0c594e6b6371f6c438c9eab5e96ca8ad5aad97ff08e91b12daa0cebbd16976",
    "leaf_hash": "5ff1b62d9859be845a4fd52988c14c6586ccd764d851f3469be0b227d092b9b45ff1b62d9859be845a4fd52988c14c6586ccd764d851f3469be0b227d092b9b4"
   },
   {
    "index": 1,
    "digest": "1b962e5b8339e460b814830e5ad5f0ba7d15b3cc5c670ec39bdcc52acc0b08681b962e5b8339e460b814830e5ad5f0ba7d15b3cc5c670ec39bdcc52acc0b0868",
    "leaf_hash": "8b2bdc4366761335d706df3c40ceed120ce79da75616d6d098d02f8fe5f519a18b2bdc4366761335d706df3c40ceed120ce79da75616d6d098d02f8fe5f519a1"
   },
   {
    "index": 2,
    "digest": "8f04b891acd65a8443375157487c7f0f748bef25db817aae93bafd228f48e6818f04b891acd65a8443375157487c7f0f748bef25db817aae93bafd228f48e681",
    "leaf_hash": "211d85a8937b5ad4473422bde943a27d381146181dd2b4f27eb9d98ad73c600e211d85a8937b5ad4473422bde943a27d381146181dd2b4f27eb9d98ad73c600e"
   },
   {
    "index": 3,
    "digest": "e2586251588468c0462b2ebba979677bb92ebfb2cf218ec7496e5559a9f3d9a0e2586251588468c0462b2ebba979677bb92ebfb2cf218ec7496e5559a9f3d9a0",
    "leaf_hash": "e6371e36de342424b7d64147abe0de382c269f49efbab65d8dcf2950a066a5cbe6371e36de342424b7d64147abe0de382c269f49efbab65d8dcf2950a066a5cb"
   },
   {
    "index": 4,
    "digest": "e6782cb386e85a6676fb1f3ce6d4a5757935751a57f9e36626672032d462a81fe6782cb386e85a6676fb1f3ce6d4a5757935751a57f9e36626672032d462a81f",
    "leaf_hash": "d0f817413d07d70cda657cc81ed68d2c04477d611e78fbfe5bd0622b36ce2799d0f817413d07d70cda657cc81ed68d2c04477d611e78fbfe5bd0622b36ce2799"
   }
  ]
 },
 "checkpoint": {
  "available": true,
  "size": 2,
  "root": "eb9c83d89d4c3b2d2d3a1d4a0e3e7049c3f0f5fc2a0f28d836affc94530bc53eeb9c83d89d4c3b2d2d3a1d4a0e3e7049c3f0f5fc2a0f28d836affc94530bc53e",
  "leaves": [
   {
    "index": 0,
    "epoch_day": 20261112,
    "day_root": "7a9f8ff18719e813ef4ca24c1f0d617d50238f9e32d1667d1dca2e9e69343ffb7a9f8ff18719e813ef4ca24c1f0d617d50238f9e32d1667d1dca2e9e69343ffb",
    "leaf": "1d416a54462613ca1c405c22a555f05a052f3823ed6b5f2ab61e8767f45c62411d416a54462613ca1c405c22a555f05a052f3823ed6b5f2ab61e8767f45c6241"
   },
   {
    "index": 1,
    "epoch_day": 20261113,
    "day_root": "e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2",
    "leaf": "4c943e98fdfcf4eb485242d0277f4cd50f6a0773cf78507dc503b4343fc4569e4c943e98fdfcf4eb485242d0277f4cd50f6a0773cf78507dc503b4343fc4569e"
   }
  ]
 },
 "registry": {
  "available": false,
  "size": null,
  "root": null,
  "keys_registered": 0,
  "reason": "wire v1 defines no registry tree; the leaf encoding is wire v2 Section 9 item 10 and root authentication is D-19, both unruled"
 }
};
export const SAMPLE_PROOF: ReceiptProof = {
 "receipt_id": "SAMPLE-0003",
 "epoch_day": 20261113,
 "wire": {
  "version": "v1",
  "hash": "sha512",
  "leaf_prefix_hex": "00",
  "node_prefix_hex": "01",
  "day_tree": "sorted set (D149); no consistency proof",
  "checkpoint_domain": "harmos/epoch/checkpoint/v1\\0",
  "frozen": false,
  "v2": "D-3 per-tree tags and D140 SHA-512 are wire v2; not implemented. v1 is what scripts/anchor_epoch.py commits."
 },
 "leaf": {
  "digest": "8f04b891acd65a8443375157487c7f0f748bef25db817aae93bafd228f48e6818f04b891acd65a8443375157487c7f0f748bef25db817aae93bafd228f48e681",
  "leaf_hash": "211d85a8937b5ad4473422bde943a27d381146181dd2b4f27eb9d98ad73c600e211d85a8937b5ad4473422bde943a27d381146181dd2b4f27eb9d98ad73c600e"
 },
 "day": {
  "index": 2,
  "size": 5,
  "path": [
   "e6371e36de342424b7d64147abe0de382c269f49efbab65d8dcf2950a066a5cbe6371e36de342424b7d64147abe0de382c269f49efbab65d8dcf2950a066a5cb",
   "dc8c34ba422672f706c141f645693eca8b7cfd1fba474fc95fdefc2ab237f71ddc8c34ba422672f706c141f645693eca8b7cfd1fba474fc95fdefc2ab237f71d",
   "d0f817413d07d70cda657cc81ed68d2c04477d611e78fbfe5bd0622b36ce2799d0f817413d07d70cda657cc81ed68d2c04477d611e78fbfe5bd0622b36ce2799"
  ],
  "root": "e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2e7929ad0e47ec9540c56abc8694b195a0eae1bc8775709dd42285d2dfb6ac9b2",
  "verified": true
 },
 "checkpoint": {
  "index": 1,
  "size": 2,
  "leaf": "4c943e98fdfcf4eb485242d0277f4cd50f6a0773cf78507dc503b4343fc4569e4c943e98fdfcf4eb485242d0277f4cd50f6a0773cf78507dc503b4343fc4569e",
  "path": [
   "43812d63a9db983357322de3877c16771166ee1bfcf1b64e26029b815cece39943812d63a9db983357322de3877c16771166ee1bfcf1b64e26029b815cece399"
  ],
  "root": "eb9c83d89d4c3b2d2d3a1d4a0e3e7049c3f0f5fc2a0f28d836affc94530bc53eeb9c83d89d4c3b2d2d3a1d4a0e3e7049c3f0f5fc2a0f28d836affc94530bc53e",
  "verified": true
 },
 "anchor": null
};
