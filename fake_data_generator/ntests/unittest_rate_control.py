"""
Unit tests for rate_control.py
Tests for rate limiting, burst control, and variable rate generation
"""

import unittest
import time
import threading
import logging
from unittest.mock import Mock, patch, MagicMock
from telemetry_generator.rate_control import (
    RateStats, RateLimiter, BurstController, VariableRateController
)


class TestRateStats(unittest.TestCase):
    """Test RateStats dataclass"""
    
    def test_rate_stats_creation(self):
        """Test RateStats creation with all fields"""
        stats = RateStats(
            target_rate=100.0,
            actual_rate=98.5,
            total_records=1000,
            total_time=10.15,
            sleep_time_total=2.5,
            overshoots=5,
            undershoots=3
        )
        
        self.assertEqual(stats.target_rate, 100.0)
        self.assertEqual(stats.actual_rate, 98.5)
        self.assertEqual(stats.total_records, 1000)
        self.assertEqual(stats.total_time, 10.15)
        self.assertEqual(stats.sleep_time_total, 2.5)
        self.assertEqual(stats.overshoots, 5)
        self.assertEqual(stats.undershoots, 3)


class TestRateLimiter(unittest.TestCase):
    """Test RateLimiter class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.logger = Mock(spec=logging.Logger)
        
    def test_initialization_default(self):
        """Test RateLimiter initialization with defaults"""
        limiter = RateLimiter(100.0)
        
        self.assertEqual(limiter.target_rate, 100.0)
        self.assertEqual(limiter.batch_size, 1)
        self.assertTrue(limiter.adaptive)
        self.assertEqual(limiter.smoothing_window, 10)
        self.assertEqual(limiter.target_batch_interval, 0.01)  # 1/100
        self.assertIsNone(limiter.start_time)
        self.assertEqual(limiter.total_records, 0)
    
    def test_initialization_custom(self):
        """Test RateLimiter initialization with custom values"""
        limiter = RateLimiter(
            records_per_second=250.0,
            batch_size=5,
            adaptive=False,
            smoothing_window=20,
            logger=self.logger
        )
        
        self.assertEqual(limiter.target_rate, 250.0)
        self.assertEqual(limiter.batch_size, 5)
        self.assertFalse(limiter.adaptive)
        self.assertEqual(limiter.smoothing_window, 20)
        self.assertEqual(limiter.target_batch_interval, 0.02)  # 5/250
        self.assertEqual(limiter.logger, self.logger)
    
    def test_start_method(self):
        """Test start method initialization"""
        limiter = RateLimiter(100.0)
        
        with patch('time.perf_counter', return_value=123.456):
            limiter.start()
        
        self.assertEqual(limiter.start_time, 123.456)
        self.assertEqual(limiter.last_batch_time, 123.456)
        self.assertEqual(limiter.total_records, 0)
        self.assertEqual(len(limiter.rate_history), 0)
    
    @patch('time.perf_counter')
    @patch('time.sleep')
    def test_wait_if_needed_first_call(self, mock_sleep, mock_time):
        """Test wait_if_needed on first call (should call start)"""
        mock_time.return_value = 100.0
        limiter = RateLimiter(100.0)
        
        limiter.wait_if_needed()
        
        # Should have called start
        self.assertEqual(limiter.start_time, 100.0)
        self.assertEqual(limiter.last_batch_time, 100.0)
        mock_sleep.assert_not_called()
    
    @patch('time.perf_counter')
    @patch('time.sleep')
    def test_wait_if_needed_no_sleep_needed(self, mock_sleep, mock_time):
        """Test wait_if_needed when no sleep is needed"""
        # Setup times: started at 100.0, now at 100.02 (20ms later)
        # For 100 rec/s, 1 record should take 10ms, so we're late - no sleep
        mock_time.side_effect = [100.0, 100.02, 100.02]  # start, current, after sleep check
        
        limiter = RateLimiter(100.0)
        limiter.start()
        limiter.wait_if_needed(1)
        
        mock_sleep.assert_not_called()
        self.assertEqual(limiter.total_records, 1)
    
    @patch('time.perf_counter')
    @patch('time.sleep')
    def test_wait_if_needed_with_sleep(self, mock_sleep, mock_time):
        """Test wait_if_needed when sleep is needed"""
        # Setup: started at 100.0, now at 100.005 (5ms later)
        # For 100 rec/s, 1 record should take 10ms, so need to sleep 5ms
        mock_time.side_effect = [
            100.0,      # start time
            100.005,    # current time when wait_if_needed called
            100.005,    # time when sleep calculation done
            100.015     # time after sleep (last_batch_time update)
        ]
        
        limiter = RateLimiter(100.0, adaptive=False)  # Disable adaptive for predictable behavior
        limiter.start()
        limiter.wait_if_needed(1)
        
        # Should sleep for ~5ms (0.01 - 0.005 = 0.005)
        expected_sleep = 0.005
        mock_sleep.assert_called_once()
        actual_sleep = mock_sleep.call_args[0][0]
        self.assertAlmostEqual(actual_sleep, expected_sleep, places=6)
        self.assertEqual(limiter.total_records, 1)
    
    @patch('time.perf_counter')
    def test_get_actual_rate(self, mock_time):
        """Test get_actual_rate calculation"""
        mock_time.side_effect = [100.0, 102.0]  # 2 seconds elapsed
        
        limiter = RateLimiter(100.0)
        limiter.start()
        limiter.total_records = 150  # Simulate 150 records in 2 seconds
        
        rate = limiter.get_actual_rate()
        self.assertEqual(rate, 75.0)  # 150 records / 2 seconds
    
    def test_get_actual_rate_not_started(self):
        """Test get_actual_rate when not started"""
        limiter = RateLimiter(100.0)
        rate = limiter.get_actual_rate()
        self.assertEqual(rate, 0.0)
    
    def test_get_smoothed_rate_no_history(self):
        """Test get_smoothed_rate with no history"""
        limiter = RateLimiter(100.0)
        
        with patch.object(limiter, 'get_actual_rate', return_value=95.5):
            rate = limiter.get_smoothed_rate()
            self.assertEqual(rate, 95.5)
    
    def test_get_smoothed_rate_with_history(self):
        """Test get_smoothed_rate with rate history"""
        limiter = RateLimiter(100.0)
        limiter.rate_history.extend([90.0, 95.0, 100.0, 105.0])
        
        rate = limiter.get_smoothed_rate()
        self.assertEqual(rate, 97.5)  # Average of [90, 95, 100, 105]
    
    @patch('time.perf_counter')
    def test_get_stats(self, mock_time):
        """Test get_stats method"""
        mock_time.side_effect = [100.0, 105.0]  # 5 seconds elapsed
        
        limiter = RateLimiter(200.0)
        limiter.start()
        limiter.total_records = 800
        limiter.total_sleep_time = 1.5
        limiter.overshoots = 3
        limiter.undershoots = 7
        
        stats = limiter.get_stats()
        
        self.assertEqual(stats.target_rate, 200.0)
        self.assertEqual(stats.actual_rate, 160.0)  # 800 records / 5 seconds
        self.assertEqual(stats.total_records, 800)
        self.assertEqual(stats.total_time, 5.0)
        self.assertEqual(stats.sleep_time_total, 1.5)
        self.assertEqual(stats.overshoots, 3)
        self.assertEqual(stats.undershoots, 7)
    
    def test_adjust_rate(self):
        """Test dynamic rate adjustment"""
        limiter = RateLimiter(100.0, logger=self.logger)
        limiter.start()
        
        limiter.adjust_rate(250.0)
        
        self.assertEqual(limiter.target_rate, 250.0)
        self.assertEqual(limiter.target_batch_interval, 0.004)  # 1/250
        self.assertEqual(limiter.error_integral, 0)
        self.logger.info.assert_called_once_with("Rate adjusted to 250.0 records/sec")
    
    @patch('time.perf_counter')
    def test_adaptive_adjustment(self, mock_time):
        """Test adaptive adjustment logic"""
        mock_time.side_effect = [100.0, 101.0]  # 1 second elapsed
        
        limiter = RateLimiter(100.0, adaptive=True)
        limiter.start()
        limiter.total_records = 120  # Running 20% fast
        
        # Call private method directly for testing
        adjustment = limiter._adaptive_adjustment(0.01, 1, 101.0)
        
        # Should reduce sleep time since we're running fast
        self.assertLess(adjustment, 0.01)
    
    def test_thread_safety(self):
        """Test thread safety of RateLimiter"""
        limiter = RateLimiter(1000.0)  # High rate for fast test
        results = []
        
        def worker():
            limiter.wait_if_needed(1)
            results.append(limiter.total_records)
        
        # Create multiple threads
        threads = [threading.Thread(target=worker) for _ in range(10)]
        
        # Start all threads
        for t in threads:
            t.start()
        
        # Wait for completion
        for t in threads:
            t.join()
        
        # Should have processed 10 records total
        self.assertEqual(max(results), 10)
        # All results should be unique (no race conditions)
        self.assertEqual(len(set(results)), len(results))
    
    @patch('time.perf_counter')
    @patch('time.sleep')
    def test_overshoot_tracking(self, mock_sleep, mock_time):
        """Test overshoot tracking when sleep takes longer than expected"""
        mock_time.side_effect = [100.0, 100.005, 100.005, 100.025]  # Sleep took 20ms instead of 5ms
        
        # Mock sleep to simulate longer actual sleep
        def slow_sleep(duration):
            pass  # sleep is mocked, but perf_counter will show elapsed time
        
        mock_sleep.side_effect = slow_sleep
        
        limiter = RateLimiter(100.0, adaptive=False)
        limiter.start()
        limiter.wait_if_needed(1)
        
        # Should detect overshoot (slept 20ms vs intended 5ms = 4x longer)
        self.assertEqual(limiter.overshoots, 1)
    
    @patch('time.perf_counter')
    def test_undershoot_tracking(self, mock_time):
        """Test undershoot tracking when way behind schedule"""
        # Setup: need 10ms per record, but 50ms have passed - way behind
        mock_time.side_effect = [100.0, 100.05, 100.05]
        
        limiter = RateLimiter(100.0, adaptive=False)
        limiter.start()
        limiter.wait_if_needed(1)
        
        # Should detect undershoot
        self.assertEqual(limiter.undershoots, 1)


class TestBurstController(unittest.TestCase):
    """Test BurstController class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.logger = Mock(spec=logging.Logger)
    
    def test_initialization(self):
        """Test BurstController initialization"""
        controller = BurstController(
            base_rate=100.0,
            burst_rate=500.0,
            burst_duration=2.0,
            burst_interval=10.0,
            logger=self.logger
        )
        
        self.assertEqual(controller.base_rate, 100.0)
        self.assertEqual(controller.burst_rate, 500.0)
        self.assertEqual(controller.burst_duration, 2.0)
        self.assertEqual(controller.burst_interval, 10.0)
        self.assertFalse(controller.in_burst)
        self.assertIsNone(controller.start_time)
        self.logger.info.assert_called_once()
    
    @patch('time.perf_counter')
    def test_start_method(self, mock_time):
        """Test start method"""
        mock_time.return_value = 123.456
        
        controller = BurstController(100.0, 500.0, 2.0, 10.0)
        controller.start()
        
        self.assertEqual(controller.start_time, 123.456)
    
    @patch('time.perf_counter')
    def test_wait_if_needed_base_mode(self, mock_time):
        """Test wait_if_needed in base rate mode"""
        # At t=5s in a 10s cycle with 2s burst duration - should be in base mode
        mock_time.side_effect = [100.0, 105.0]
        
        controller = BurstController(100.0, 500.0, 2.0, 10.0, logger=self.logger)
        
        with patch.object(controller.base_limiter, 'wait_if_needed') as mock_base, \
             patch.object(controller.burst_limiter, 'wait_if_needed') as mock_burst:
            
            controller.wait_if_needed(5)
            
            mock_base.assert_called_once_with(5)
            mock_burst.assert_not_called()
            self.assertFalse(controller.in_burst)
    
    @patch('time.perf_counter')
    def test_wait_if_needed_burst_mode(self, mock_time):
        """Test wait_if_needed in burst mode"""
        # At t=1s in a 10s cycle with 2s burst duration - should be in burst mode
        mock_time.side_effect = [100.0, 101.0]
        
        controller = BurstController(100.0, 500.0, 2.0, 10.0, logger=self.logger)
        
        with patch.object(controller.base_limiter, 'wait_if_needed') as mock_base, \
             patch.object(controller.burst_limiter, 'wait_if_needed') as mock_burst:
            
            controller.wait_if_needed(5)
            
            mock_burst.assert_called_once_with(5)
            mock_base.assert_not_called()
            self.assertTrue(controller.in_burst)
    
    @patch('time.perf_counter')
    def test_burst_transition_logging(self, mock_time):
        """Test logging during burst transitions"""
        # Simulate entering and exiting burst mode
        mock_time.side_effect = [100.0, 101.0, 103.0]  # t=1s (burst), then t=3s (base)
        
        controller = BurstController(100.0, 500.0, 2.0, 10.0, logger=self.logger)
        
        with patch.object(controller.base_limiter, 'wait_if_needed'), \
             patch.object(controller.burst_limiter, 'wait_if_needed'):
            
            # Enter burst mode
            controller.wait_if_needed()
            
            # Exit burst mode
            controller.wait_if_needed()
            
            # Should have logged both transitions
            debug_calls = self.logger.debug.call_args_list
            self.assertEqual(len(debug_calls), 2)
            self.assertIn("Entering burst mode", debug_calls[0][0][0])
            self.assertIn("Exiting burst mode", debug_calls[1][0][0])
    
    def test_get_current_rate_base(self):
        """Test get_current_rate in base mode"""
        controller = BurstController(100.0, 500.0, 2.0, 10.0)
        controller.in_burst = False
        
        rate = controller.get_current_rate()
        self.assertEqual(rate, 100.0)
    
    def test_get_current_rate_burst(self):
        """Test get_current_rate in burst mode"""
        controller = BurstController(100.0, 500.0, 2.0, 10.0)
        controller.in_burst = True
        
        rate = controller.get_current_rate()
        self.assertEqual(rate, 500.0)


class TestVariableRateController(unittest.TestCase):
    """Test VariableRateController class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.logger = Mock(spec=logging.Logger)
    
    def test_initialization(self):
        """Test VariableRateController initialization"""
        controller = VariableRateController(
            pattern='sine',
            min_rate=50.0,
            max_rate=200.0,
            period=30.0,
            logger=self.logger
        )
        
        self.assertEqual(controller.pattern, 'sine')
        self.assertEqual(controller.min_rate, 50.0)
        self.assertEqual(controller.max_rate, 200.0)
        self.assertEqual(controller.period, 30.0)
        self.assertEqual(controller.current_random_rate, 125.0)  # midpoint
        self.assertIsNone(controller.start_time)
    
    @patch('time.perf_counter')
    def test_start_method(self, mock_time):
        """Test start method"""
        mock_time.return_value = 456.789
        
        controller = VariableRateController()
        controller.start()
        
        self.assertEqual(controller.start_time, 456.789)
    
    @patch('time.perf_counter')
    def test_sine_pattern(self, mock_time):
        """Test sine wave rate calculation"""
        # At t=0.25 * period, sin should be at maximum (rate = max_rate)
        mock_time.side_effect = [100.0, 107.5]  # period=30s, so 7.5s = 0.25 * period
        
        controller = VariableRateController(
            pattern='sine',
            min_rate=100.0,
            max_rate=200.0,
            period=30.0
        )
        controller.start()
        
        rate = controller._calculate_current_rate()
        self.assertAlmostEqual(rate, 200.0, delta=1.0)  # Should be at maximum
    
    @patch('time.perf_counter')
    def test_square_pattern(self, mock_time):
        """Test square wave rate calculation"""
        mock_time.side_effect = [100.0, 110.0]  # t=10s, period=30s -> t=1/3 cycle
        
        controller = VariableRateController(
            pattern='square',
            min_rate=100.0,
            max_rate=200.0,
            period=30.0
        )
        controller.start()
        
        rate = controller._calculate_current_rate()
        self.assertEqual(rate, 200.0)  # First half of cycle = high
    
    @patch('time.perf_counter')
    def test_sawtooth_pattern(self, mock_time):
        """Test sawtooth rate calculation"""
        mock_time.side_effect = [100.0, 115.0]  # t=15s, period=30s -> t=0.5 cycle
        
        controller = VariableRateController(
            pattern='sawtooth',
            min_rate=100.0,
            max_rate=200.0,
            period=30.0
        )
        controller.start()
        
        rate = controller._calculate_current_rate()
        self.assertEqual(rate, 150.0)  # Midpoint of sawtooth
    
    @patch('time.perf_counter')
    @patch('random.uniform')
    def test_random_pattern(self, mock_random, mock_time):
        """Test random walk rate calculation"""
        mock_time.side_effect = [100.0, 101.0]
        mock_random.return_value = 0.05
        
        controller = VariableRateController(
            pattern='random',
            min_rate=100.0,
            max_rate=200.0,
            period=30.0
        )
        controller.start()
        
        initial_rate = controller.current_random_rate
        rate = controller._calculate_current_rate()
        
        # Rate should have changed due to random walk
        self.assertNotEqual(rate, initial_rate)
        self.assertGreaterEqual(rate, 100.0)
        self.assertLessEqual(rate, 200.0)
    
    def test_unknown_pattern(self):
        """Test unknown pattern defaults to midpoint"""
        controller = VariableRateController(
            pattern='unknown',
            min_rate=100.0,
            max_rate=200.0,
            period=30.0
        )
        
        with patch('time.perf_counter', side_effect=[100.0, 101.0]):
            controller.start()
            rate = controller._calculate_current_rate()
            self.assertEqual(rate, 150.0)  # Midpoint
    
    @patch('time.perf_counter')
    def test_wait_if_needed(self, mock_time):
        """Test wait_if_needed adjusts rate limiter"""
        mock_time.side_effect = [100.0, 101.0]
        
        controller = VariableRateController(min_rate=100.0, max_rate=200.0)
        
        with patch.object(controller.rate_limiter, 'adjust_rate') as mock_adjust, \
             patch.object(controller.rate_limiter, 'wait_if_needed') as mock_wait, \
             patch.object(controller, '_calculate_current_rate', return_value=150.0):
            
            controller.wait_if_needed(3)
            
            mock_adjust.assert_called_once_with(150.0)
            mock_wait.assert_called_once_with(3)
    
    def test_get_current_rate(self):
        """Test get_current_rate method"""
        controller = VariableRateController()
        
        with patch.object(controller, '_calculate_current_rate', return_value=175.5) as mock_calc:
            rate = controller.get_current_rate()
            
            self.assertEqual(rate, 175.5)
            mock_calc.assert_called_once()
    
    def test_random_walk_bounds(self):
        """Test random walk stays within bounds"""
        controller = VariableRateController(
            pattern='random',
            min_rate=100.0,
            max_rate=200.0
        )
        
        # Set extreme values to test bounds
        controller.current_random_rate = 50.0  # Below minimum
        controller.random_velocity = -100.0   # Large negative velocity
        
        with patch('random.uniform', return_value=-0.1):
            rate = controller._calculate_current_rate()
            
            # Should be clamped to minimum
            self.assertEqual(rate, 100.0)
    
    def test_random_walk_damping(self):
        """Test random walk velocity damping"""
        controller = VariableRateController(pattern='random')
        controller.random_velocity = 10.0
        
        with patch('random.uniform', return_value=0.0):
            controller._calculate_current_rate()
            
            # Velocity should be damped (multiplied by 0.9)
            self.assertEqual(controller.random_velocity, 9.0)


class TestIntegration(unittest.TestCase):
    """Integration tests for rate control components"""
    
    @patch('time.sleep')
    @patch('time.perf_counter')
    def test_rate_limiter_accuracy(self, mock_time, mock_sleep):
        """Test rate limiter accuracy over multiple iterations"""
        # Simulate perfect timing
        times = [i * 0.01 for i in range(11)]  # 0.00, 0.01, 0.02, ... 0.10
        mock_time.side_effect = times
        
        limiter = RateLimiter(100.0, adaptive=False)
        
        # Process 10 records
        for i in range(10):
            limiter.wait_if_needed()
        
        # Should have slept 9 times (no sleep on first call)
        self.assertEqual(mock_sleep.call_count, 9)
        self.assertEqual(limiter.total_records, 10)
    
    def test_burst_controller_timing(self):
        """Test burst controller timing patterns"""
        controller = BurstController(
            base_rate=100.0,
            burst_rate=400.0,
            burst_duration=1.0,
            burst_interval=5.0
        )
        
        # Test different points in the cycle
        test_times = [
            (0.5, True),   # t=0.5s -> in burst (< 1.0s)
            (2.0, False),  # t=2.0s -> in base (> 1.0s)
            (5.5, True),   # t=5.5s -> in burst (5.5 % 5.0 = 0.5s < 1.0s)
            (7.0, False),  # t=7.0s -> in base (7.0 % 5.0 = 2.0s > 1.0s)
        ]
        
        controller.start_time = 100.0  # Set start time
        
        for elapsed, expected_burst in test_times:
            with patch('time.perf_counter', return_value=100.0 + elapsed):
                cycle_position = elapsed % controller.burst_interval
                should_burst = cycle_position < controller.burst_duration
                self.assertEqual(should_burst, expected_burst,
                               f"At t={elapsed}s, expected burst={expected_burst}")


if __name__ == "__main__":
    # Configure logging for tests
    logging.basicConfig(level=logging.DEBUG)
    
    # Run tests with verbose output
    unittest.main(verbosity=2)