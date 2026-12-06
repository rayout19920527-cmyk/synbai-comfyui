package jp.synbai.h3.api

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ModelsTest {

    private fun readFixture(name: String): String =
        requireNotNull(javaClass.classLoader?.getResourceAsStream("fixtures/$name")) {
            "fixture not found: $name"
        }.bufferedReader().use { it.readText() }

    @Test
    fun decodesHealthFixture() {
        val h = H3Json.decodeFromString(Health.serializer(), readFixture("health.json"))
        assertTrue(h.ok)
    }

    @Test
    fun decodesCapabilitiesFixture() {
        val c = H3Json.decodeFromString(Capabilities.serializer(), readFixture("capabilities.json"))
        assertTrue(c.kinds.isNotEmpty())
    }

    @Test
    fun decodesJobsFixtures() {
        val list = H3Json.decodeFromString(
            kotlinx.serialization.builtins.ListSerializer(Job.serializer()),
            readFixture("jobs_list.json"),
        )
        assertTrue(list.isNotEmpty())
        val done = H3Json.decodeFromString(Job.serializer(), readFixture("job_done.json"))
        assertEquals("done", done.state)
        assertTrue(done.isTerminal)
        assertFalse(done.isActive)
    }

    @Test
    fun decodesErrorAndPreviewFixtures() {
        val err = H3Client.parseError(readFixture("error_400.json"))
        assertTrue(err.message().isNotBlank())
        val prev = H3Json.decodeFromString(PreviewResponse.serializer(), readFixture("preview.json"))
        assertNotNull(prev.prompt_submitted)
    }

    @Test
    fun decodesColabH3ImageCapabilitiesAndTuning() {
        val capsJson = """
            {
              "kinds": ["image"],
              "resolutions": ["3328x4992", "4096x4096"],
              "megapixels": [4.0, 16.0],
              "features": {"krea2": true, "h3_image": true, "llm_free_only": true},
              "image": {
                "checkpoints": ["minimax_h3_image_pruned_int8_convrot.safetensors", "custom/my_model.safetensors"],
                "checkpoint_default": "minimax_h3_image_pruned_int8_convrot.safetensors",
                "scene_types": ["solo", "pov", "oral", "sex", "lesbian"],
                "size_default": {"width": 3328, "height": 4992},
                "size_max": 6272,
                "count_max": 200,
                "pool_max": 30,
                "tuning_range": {
                  "krea2_s_noise": [0.0, 2.0],
                  "krea2_s_noise_end": [0.0, 2.0],
                  "krea2_steps": [2, 12],
                  "krea2_megapixels": [4, 16],
                  "krea2_use_heretic_te": [0, 1]
                },
                "tuning_default": {
                  "krea2_s_noise": 0.9,
                  "krea2_s_noise_end": 0.9,
                  "krea2_steps": 6,
                  "krea2_megapixels": 16,
                  "krea2_use_heretic_te": 1,
                  "krea2_scheduler": "simple"
                },
                "sampling_presets": {
                  "lcm_smooth": "LCM 0.9/0.9"
                },
                "sec_per_image": 60.0
              }
            }
        """.trimIndent()
        val caps = H3Json.decodeFromString(Capabilities.serializer(), capsJson)
        val img = requireNotNull(caps.image)
        assertEquals(3328, img.size_default.width)
        assertEquals(4992, img.size_default.height)
        assertEquals(6272, img.size_max)

        // 整数レンジと小数レンジの区別が崩れないこと（CLAUDE.md 重要契約）
        assertFalse(img.tuning_range["krea2_s_noise"]!!.rangeIsInt())
        assertFalse(img.tuning_range["krea2_s_noise_end"]!!.rangeIsInt())
        assertTrue(img.tuning_range["krea2_steps"]!!.rangeIsInt())
        assertTrue(img.tuning_range["krea2_megapixels"]!!.rangeIsInt())
        assertTrue(img.tuning_range["krea2_use_heretic_te"]!!.rangeIsInt())

        // 文字列 (krea2_scheduler) が混ざっていても asDoubles() で落ちないこと
        val doubles = img.tuning_default.asDoubles()
        assertEquals(0.9, doubles["krea2_s_noise"]!!, 1e-9)
        assertEquals(16.0, doubles["krea2_megapixels"]!!, 1e-9)
        assertFalse(doubles.containsKey("krea2_scheduler"))
    }

    @Test
    fun decodesUnifiedColabEngineModel() {
        val eng = H3Json.decodeFromString(
            Krea2Engine.serializer(),
            """{"ok":true,"current":"krea2","available":["h3_image","krea2"]}""",
        )
        assertTrue(eng.ok)
        assertEquals("krea2", eng.current)
        assertEquals(listOf("h3_image", "krea2"), eng.available)

        val llm = H3Json.decodeFromString(
            Krea2Llm.serializer(),
            """{"ok":true,"current":"x-ai/grok-4.7","free_only":false,"has_key":false,"presets":[{"id":"x-ai/grok-4.7","label":"Grok 4.7","note":"最新"}]}""",
        )
        assertTrue(llm.ok)
        assertEquals("x-ai/grok-4.7", llm.current)
        assertFalse(llm.free_only)
        assertFalse(llm.has_key)
        assertEquals(1, llm.presets.size)
    }

    @Test
    fun clientAbsoluteUrlNormalization() {
        val c = H3Client("https://example.app.lhr.life/", "tok123")
        assertEquals("https://example.app.lhr.life/v1/krea2/images/abc", c.absolute("/v1/krea2/images/abc"))
        assertEquals("https://example.app.lhr.life/v1/health", c.absolute("v1/health"))
        assertEquals("https://other.example/x.png", c.absolute("https://other.example/x.png"))
    }

    @Test
    fun decryptsPythonGeneratedEndpointVectorAndNormalizesDriveUrls() {
        // Python h3_image_app_server.encrypt_endpoint_payload() 実出力ベクタとの完全相互運用テスト
        val pyVector = """{"v":1,"alg":"AES-256-GCM","nonce":"GjCK/mkkWRUB9s5f","ct":"8IONl+GOA9Q9lXxsPSPMJ3OfZSOZfRaI3Guam+YSZ72WdPi1J/yaxMI0RV7sZ+iZsXYmFeyoueZNJOdJBgSA0F+9ifw9BGsXCys3Vhst5nzYKDDWWpoMftsEZXvsnDgpEPOHXtvMugGkUitU6tuYpC6Dd2i0gMaqEziaKJn9WzaMeH2nZV5qFTd9ndQ="}"""
        val ep = EndpointSync.decryptEndpoint("test-secret-token-123", pyVector)
        assertEquals("https://new-colab-node.trycloudflare.com", ep.url)
        assertEquals("3d2e1e355e", ep.fp)
        assertEquals(1796243794L, ep.updated_at)
        assertEquals("colab-unified", ep.backend)

        // 別トークンは復号失敗すること
        var failedWrongTok = false
        try {
            EndpointSync.decryptEndpoint("wrong-token", pyVector)
        } catch (_: Exception) {
            failedWrongTok = true
        }
        assertTrue(failedWrongTok)

        // Google Drive URL 正規化
        assertEquals(
            "https://drive.google.com/uc?export=download&id=1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy",
            EndpointSync.normalizeSyncUrl("https://drive.google.com/open?id=1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy"),
        )
        assertEquals(
            "https://drive.google.com/uc?export=download&id=1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy",
            EndpointSync.normalizeSyncUrl("https://drive.google.com/file/d/1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy/view?usp=sharing"),
        )
        assertEquals(
            "https://drive.google.com/uc?export=download&id=1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy",
            EndpointSync.normalizeSyncUrl("1ZEQVvlcuOuWcTbgidbiro9g6dwjUoDCy"),
        )
    }
}
