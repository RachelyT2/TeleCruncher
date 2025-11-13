import unittest
from unittest.mock import patch, MagicMock
import random

import telemetry_generator.gpu_accelerator
import numpy as np

class TestGPUAcceleratedGenerator(unittest.TestCase):

    def test_batch_size_zero(self):
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        result_int = gen.generate_batch_int(0, 5)
        result_float = gen.generate_batch_float(0, 5)
        self.assertEqual(result_int, [])
        self.assertEqual(result_float, [])

    def test_generate_batch_int_python_fallback(self):
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch = gen.generate_batch_int(5, 3)
        self.assertEqual(len(batch), 5)
        self.assertEqual(len(batch[0]), 3)
        for row in batch:
            for val in row:
                self.assertIsInstance(val, int)

    def test_generate_batch_float_python_fallback(self):
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch = gen.generate_batch_float(5, 4)
        self.assertEqual(len(batch), 5)
        self.assertEqual(len(batch[0]), 4)
        for row in batch:
            for val in row:
                self.assertIsInstance(val, float)

    def test_generate_batch_int_with_numpy(self):
        if not telemetry_generator.gpu_accelerator.HAS_NUMPY:
            self.skipTest("NumPy not available")
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch = gen.generate_batch_int(4, 2)
        self.assertEqual(len(batch), 4)
        self.assertEqual(len(batch[0]), 2)

    def test_generate_batch_float_with_numpy(self):
        if not telemetry_generator.gpu_accelerator.HAS_NUMPY:
            self.skipTest("NumPy not available")
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch = gen.generate_batch_float(3, 3)
        self.assertEqual(len(batch), 3)
        self.assertEqual(len(batch[0]), 3)

    def test_max_bits_one(self):
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch = gen.generate_batch_int(5, 5, max_bits=1)
        for row in batch:
            for val in row:
                self.assertIn(val, [0, 1])

    def test_num_fields_zero(self):
        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=False)
        batch_int = gen.generate_batch_int(3, 0)
        batch_float = gen.generate_batch_float(3, 0)
        self.assertEqual(batch_int, [[], [], []])
        self.assertEqual(batch_float, [[], [], []])

    def test_gpu_memory_transfer_failure_fallback(self):
        mock_cp = MagicMock()
        mock_array = MagicMock()
        mock_array.get.side_effect = Exception("GPU transfer failed")
        mock_cp.random.randint.return_value = mock_array
        mock_cp.random.random.return_value = mock_array

        gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=True)
        gen.use_gpu = True
        gen.xp = mock_cp

        batch_int = gen.generate_batch_int(2, 2)
        batch_float = gen.generate_batch_float(2, 2)
        self.assertEqual(len(batch_int), 2)
        self.assertEqual(len(batch_float), 2)
        self.assertFalse(gen.use_gpu)

    def test_init_with_gpu_available(self):
        mock_cp = MagicMock()
        mock_device = MagicMock()
        mock_cp.cuda.Device.return_value = mock_device
        mock_device.use.return_value = None

        mock_array = MagicMock()
        mock_array.get.return_value = 6
        mock_cp.array.return_value = mock_array
        mock_cp.sum.return_value = mock_array

        with patch.dict('sys.modules', {'cupy': mock_cp}):
            # import in the function scope to pick up the mocked cupy
            import telemetry_generator.gpu_accelerator as ga
            gen = ga.GPUAcceleratedGenerator(use_gpu=True)
            self.assertTrue(gen.use_gpu)
            self.assertEqual(gen.xp, mock_cp)

    def test_init_with_gpu_import_error(self):
        # Mock ImportError for CuPy
        import builtins
        original_import = builtins.__import__

        def import_side_effect(name, *args, **kwargs):
            if name == 'cupy':
                raise ImportError("No CuPy")
            return original_import(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=import_side_effect):
            gen = telemetry_generator.gpu_accelerator.GPUAcceleratedGenerator(use_gpu=True)
            self.assertFalse(gen.use_gpu)
            self.assertEqual(gen.xp, np)

if __name__ == '__main__':
    unittest.main()
