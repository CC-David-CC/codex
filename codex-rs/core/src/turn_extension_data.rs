//! Carries host-owned data through settings acceptance and into each new turn.

use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionDataInit;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

/// A one-way stop for work that belongs to a single turn. Let an admitted
/// response drain so its usage and tool-call pairs remain in the transcript.
/// A new turn gets a fresh handle, even when resuming the same objective.
#[derive(Clone, Debug, Default)]
pub struct TurnWorkStop(Arc<AtomicBool>);

impl TurnWorkStop {
    pub fn request(&self) {
        self.0.store(true, Ordering::Release);
    }

    pub fn is_requested(&self) -> bool {
        self.0.load(Ordering::Acquire)
    }

    pub(crate) fn requested_in(store: &ExtensionData) -> bool {
        store.get::<Self>().is_some_and(|stop| stop.is_requested())
    }
}

/// A request that also replaces the host data inherited by future turns.
///
/// Core accepts or rejects both together. Steering leaves the running turn's
/// data unchanged. Plain requests preserve the saved data; an empty initializer
/// clears it. Values should be immutable: initializers share their values by `Arc`.
/// This data is not persisted, so hosts must supply it again on cold resume.
#[derive(Debug)]
pub struct WithTurnExtensionData<T> {
    pub(crate) request: T,
    pub(crate) turn_extension_init: Option<ExtensionDataInit>,
}

impl<T> WithTurnExtensionData<T> {
    pub fn new(request: T, turn_extension_init: ExtensionDataInit) -> Self {
        Self {
            request,
            turn_extension_init: Some(turn_extension_init),
        }
    }
}

impl<T> From<T> for WithTurnExtensionData<T> {
    fn from(request: T) -> Self {
        Self {
            request,
            turn_extension_init: None,
        }
    }
}
