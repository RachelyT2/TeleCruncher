import dpnp
import numpy as np

print("dpnp version:", dpnp.__version__)
print("MKL available:", hasattr(np, 'show_config') and 'mkl' in str(np.show_config()))
