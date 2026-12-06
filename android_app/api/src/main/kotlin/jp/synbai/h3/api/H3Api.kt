package jp.synbai.h3.api

import okhttp3.MultipartBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

/** h3_server および Colab h3_image_app_server 互換 REST API 定義。 */
interface H3Api {

    // ---- 基本 --------------------------------------------------------------------
    @GET("/v1/health")
    suspend fun health(): Health

    @GET("/v1/capabilities")
    suspend fun capabilities(): Capabilities

    @Multipart
    @POST("/v1/assets")
    suspend fun uploadAsset(@Part file: MultipartBody.Part): Asset

    @POST("/v1/preview")
    suspend fun preview(@Body req: PreviewRequest): PreviewResponse

    // ---- ジョブ ------------------------------------------------------------------
    @GET("/v1/jobs")
    suspend fun jobs(@Query("limit") limit: Int = 100): List<Job>

    @GET("/v1/jobs/{id}")
    suspend fun job(@Path("id") id: String): Job

    @POST("/v1/jobs")
    suspend fun createJob(@Body req: JobCreate): Response<Job>

    @POST("/v1/jobs/{id}/cancel")
    suspend fun cancel(@Path("id") id: String): CancelResponse

    @DELETE("/v1/jobs/{id}")
    suspend fun delete(@Path("id") id: String): Krea2Ack

    @GET("/v1/jobs/{id}/images")
    suspend fun jobImages(@Path("id") id: String): JobImages

    // ---- IMAGE（Krea2 / MiniMax-H3-Image 会話・設定・検品）-------------------------
    @POST("/v1/krea2/chat")
    suspend fun krea2Chat(@Body req: Krea2ChatRequest): Response<Krea2Ack>

    @GET("/v1/krea2/chat/history")
    suspend fun krea2ChatHistory(@Query("limit") limit: Int = 60): Krea2ChatHistory

    @POST("/v1/krea2/chat/reset")
    suspend fun krea2ChatReset(): Krea2Ack

    @POST("/v1/krea2/chat/stop")
    suspend fun krea2ChatStop(): Krea2Ack

    @GET("/v1/krea2/review")
    suspend fun krea2Review(): Krea2Review

    @POST("/v1/krea2/review/verdict")
    suspend fun krea2Verdict(@Body req: Krea2VerdictRequest): Response<Krea2VerdictResult>

    @POST("/v1/krea2/review/finalize")
    suspend fun krea2Finalize(@Body req: Krea2AlbumRequest): Krea2FinalizeResult

    @POST("/v1/krea2/review/cancel")
    suspend fun krea2CancelReview(): Krea2CancelResult

    @GET("/v1/krea2/engine")
    suspend fun krea2Engine(): Krea2Engine

    @PUT("/v1/krea2/engine")
    suspend fun krea2PutEngine(@Body req: Krea2EnginePut): Response<Krea2Engine>

    @GET("/v1/krea2/llm")
    suspend fun krea2Llm(): Krea2Llm

    @PUT("/v1/krea2/llm")
    suspend fun krea2PutLlm(@Body req: Krea2LlmPut): Response<Krea2Llm>

    @GET("/v1/krea2/tuning")
    suspend fun krea2Tuning(): Krea2Tuning

    @PUT("/v1/krea2/tuning")
    suspend fun krea2PutTuning(@Body req: Krea2TuningPut): Response<Krea2TuningResult>

    @GET("/v1/krea2/checkpoint")
    suspend fun krea2Checkpoint(): Krea2Checkpoint

    @PUT("/v1/krea2/checkpoint")
    suspend fun krea2PutCheckpoint(@Body req: Krea2CheckpointPut): Response<Krea2CheckpointResult>

    @GET("/v1/krea2/loras")
    suspend fun krea2Loras(): Krea2Loras

    @PUT("/v1/krea2/loras")
    suspend fun krea2PutLoras(@Body req: Krea2LorasPut): Response<Krea2LorasResult>

    @DELETE("/v1/krea2/loras")
    suspend fun krea2ClearLoras(): Krea2Ack

    @GET("/v1/krea2/scenes")
    suspend fun krea2Scenes(): Krea2Scenes

    @POST("/v1/krea2/scenes")
    suspend fun krea2PostScenes(@Body req: Krea2ScenesPost): Response<Krea2ScenesResult>
}
