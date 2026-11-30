//! HARMOS Seal Microservice — ML-DSA-87 signing over HTTP.
//!
//! Runs on 127.0.0.1:8092. Python backend calls it via HTTP.
//! Each process has its own liboqs version — no conflict.

use axum::{
    extract::State,
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use oqs::sig::{Algorithm, Sig};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha512};
use std::sync::Arc;
use tokio::net::TcpListener;
use tracing::{info, warn};

#[derive(Clone)]
struct AppState {
    sig: Arc<Sig>,
    public_key: Arc<Vec<u8>>,
    secret_key: Arc<Vec<u8>>,
}

#[derive(Deserialize)]
struct SignRequest {
    data_hex: String,
    #[serde(default)]
    context_hex: String,
}

#[derive(Serialize)]
struct SignResponse {
    signature_hex: String,
    public_key_hex: String,
    fingerprint: String,
    algorithm: String,
}

#[derive(Deserialize)]
struct VerifyRequest {
    data_hex: String,
    signature_hex: String,
    public_key_hex: String,
    #[serde(default)]
    context_hex: String,
}

#[derive(Serialize)]
struct VerifyResponse {
    verified: bool,
    reason: String,
}

#[derive(Serialize)]
struct HealthResponse {
    status: String,
    algorithm: String,
    fingerprint: String,
    public_key_hex: String,
    public_key_len: usize,
    liboqs_version: String,
}

fn fingerprint(pk: &[u8]) -> String {
    let mut h = Sha512::new();
    h.update(pk);
    hex::encode(h.finalize())[..16].to_string()
}

async fn health(State(state): State<AppState>) -> impl IntoResponse {
    Json(HealthResponse {
        status: "ok".to_string(),
        algorithm: "ML-DSA-87".to_string(),
        fingerprint: fingerprint(&state.public_key),
        public_key_hex: hex::encode(&*state.public_key),
        public_key_len: state.public_key.len(),
        liboqs_version: "0.13.0".to_string(),
    })
}

async fn sign(
    State(state): State<AppState>,
    Json(req): Json<SignRequest>,
) -> Result<Json<SignResponse>, (StatusCode, String)> {
    let data = hex::decode(&req.data_hex)
        .map_err(|e| (StatusCode::BAD_REQUEST, format!("data_hex: {}", e)))?;
    let ctx = if req.context_hex.is_empty() {
        Vec::new()
    } else {
        hex::decode(&req.context_hex)
            .map_err(|e| (StatusCode::BAD_REQUEST, format!("context_hex: {}", e)))?
    };

    let sk = state.sig.secret_key_from_bytes(&state.secret_key)
        .ok_or((StatusCode::INTERNAL_SERVER_ERROR, "invalid sk".to_string()))?;
    let signature = if ctx.is_empty() {
        state.sig.sign(&data, &sk)
            .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("sign: {:?}", e)))?
    } else {
        state.sig.sign_with_ctx_str(&data, &ctx, &sk)
            .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("sign_with_ctx_str: {:?}", e)))?
    };

    Ok(Json(SignResponse {
        signature_hex: hex::encode(signature.into_vec()),
        public_key_hex: hex::encode(&*state.public_key),
        fingerprint: fingerprint(&state.public_key),
        algorithm: "ML-DSA-87".to_string(),
    }))
}

async fn verify(
    State(state): State<AppState>,
    Json(req): Json<VerifyRequest>,
) -> Result<Json<VerifyResponse>, (StatusCode, String)> {
    let data = hex::decode(&req.data_hex)
        .map_err(|e| (StatusCode::BAD_REQUEST, format!("data_hex: {}", e)))?;
    let sig_bytes = hex::decode(&req.signature_hex)
        .map_err(|e| (StatusCode::BAD_REQUEST, format!("signature_hex: {}", e)))?;
    let pk_bytes = hex::decode(&req.public_key_hex)
        .map_err(|e| (StatusCode::BAD_REQUEST, format!("public_key_hex: {}", e)))?;
    let ctx = if req.context_hex.is_empty() {
        Vec::new()
    } else {
        hex::decode(&req.context_hex)
            .map_err(|e| (StatusCode::BAD_REQUEST, format!("context_hex: {}", e)))?
    };

    let signature = state.sig.signature_from_bytes(&sig_bytes)
        .ok_or((StatusCode::BAD_REQUEST, "invalid signature bytes".to_string()))?;
    let public_key = state.sig.public_key_from_bytes(&pk_bytes)
        .ok_or((StatusCode::BAD_REQUEST, "invalid public key bytes".to_string()))?;

    // liboqs applies the FIPS 204 §5.2 encoding when the context API is used.
    // Manual prepending produced a different byte string and every
    // cross-implementation signature failed.
    let result = if ctx.is_empty() {
        state.sig.verify(&data, &signature, &public_key)
    } else {
        state.sig.verify_with_ctx_str(&data, &signature, &ctx, &public_key)
    };

    Ok(Json(VerifyResponse {
        verified: result.is_ok(),
        reason: if result.is_ok() { String::new() } else { "signature mismatch".to_string() },
    }))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt::init();

    let sig = Sig::new(Algorithm::MlDsa87)
        .map_err(|e| format!("ML-DSA-87 init: {:?}", e))?;
    let (pk, sk) = sig.keypair()
        .map_err(|e| format!("keypair: {:?}", e))?;

    let state = AppState {
        sig: Arc::new(sig),
        public_key: Arc::new(pk.into_vec()),
        secret_key: Arc::new(sk.into_vec()),
    };

    info!(
        "HARMOS seal microservice starting — fingerprint={}",
        fingerprint(&state.public_key)
    );

    let app = Router::new()
        .route("/health", get(health))
        .route("/sign", post(sign))
        .route("/verify", post(verify))
        .with_state(state);

    let listener = TcpListener::bind("127.0.0.1:8092").await?;
    info!("listening on 127.0.0.1:8092");
    axum::serve(listener, app).await?;
    Ok(())
}
