# Trusted Alpha provider bundle

Place the operator-reviewed Python provider module here. It must expose the configured factory, for example:

```python
from lcse_nextgen.alpha_server import AlphaProviderBundle

def build_alpha_provider_bundle() -> AlphaProviderBundle:
    # Construct real PostgreSQL-backed application dependencies.
    # Load secrets from the deployment secret mount, never from source control.
    # Return explicit readiness checks and, optionally, protocol services.
    ...
```

Do not use unit-test fixtures, static bearer credentials, generated HMAC keys, or fake execution/readback providers for a shared Alpha environment. Pin provider versions and record the provider package digest in the deployment manifest.
