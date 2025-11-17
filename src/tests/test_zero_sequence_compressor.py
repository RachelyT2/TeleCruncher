"""
Comprehensive pytest unit tests for ZeroSequenceCompressor class.
Tests cover normal cases and edge cases for zero sequence compression.
"""

import pytest
from typing import Dict, List, Any

from src.telemetry.zero_sequence_compressor import ZeroSequenceCompressor


# ===== FIXTURES =====

@pytest.fixture
def compressor():
    """Create a fresh ZeroSequenceCompressor instance."""
    return ZeroSequenceCompressor()


@pytest.fixture
def sample_record():
    """Create a sample record with non-zero value."""
    return {
        "source_id": "GPU001",
        "timestamp": 1234567890,
        "value_bits": 42,
        "metric_id": 1
    }


@pytest.fixture
def zero_record():
    """Create a sample record with zero value."""
    return {
        "source_id": "GPU001",
        "timestamp": 1234567890,
        "value_bits": 0,
        "metric_id": 1
    }


@pytest.fixture
def record_without_value():
    """Create a record without value_bits field."""
    return {
        "source_id": "GPU001",
        "timestamp": 1234567890,
        "metric_id": 1
    }


# ===== BASIC FUNCTIONALITY TESTS =====

class TestBasicFunctionality:
    """Test basic functionality of ZeroSequenceCompressor."""

    def test_init_creates_empty_state(self, compressor):
        """Test that initialization creates empty state dictionaries."""
        assert compressor.in_zero_sequence == {}
        assert compressor.first_zero_record == {}
        assert compressor.last_zero_record == {}

    def test_single_non_zero_record(self, compressor, sample_record):
        """Test filtering a single non-zero record."""
        result = compressor.filter("GPU001", sample_record)
        assert result == [sample_record]

    def test_single_zero_record(self, compressor, zero_record):
        """Test filtering a single zero record."""
        result = compressor.filter("GPU001", zero_record)
        assert result == []  # Zero sequences are not output until closed

    def test_zero_then_non_zero(self, compressor):
        """Test filtering zero record followed by non-zero record."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 42, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2
        assert result[0]["value_bits"] == 0
        assert result[1]["value_bits"] == 42

    def test_multiple_non_zero_records(self, compressor):
        """Test filtering multiple non-zero records."""
        record1 = {"source_id": "GPU001", "value_bits": 10, "timestamp": 1}
        record2 = {"source_id": "GPU001", "value_bits": 20, "timestamp": 2}
        record3 = {"source_id": "GPU001", "value_bits": 30, "timestamp": 3}
        
        result1 = compressor.filter("GPU001", record1)
        result2 = compressor.filter("GPU001", record2)
        result3 = compressor.filter("GPU001", record3)
        
        assert result1 == [record1]
        assert result2 == [record2]
        assert result3 == [record3]


# ===== ZERO SEQUENCE TESTS =====

class TestZeroSequences:
    """Test zero sequence handling."""

    def test_single_zero_record_in_sequence(self, compressor):
        """Test a zero sequence of length 1."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 5, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2
        assert result[0] == zero
        assert result[1] == non_zero

    def test_multiple_zeros_in_sequence(self, compressor):
        """Test a zero sequence of length > 1."""
        zeros = [
            {"source_id": "GPU001", "value_bits": 0, "timestamp": i}
            for i in range(1, 4)
        ]
        non_zero = {"source_id": "GPU001", "value_bits": 42, "timestamp": 4}
        
        for zero in zeros:
            compressor.filter("GPU001", zero)
        
        result = compressor.filter("GPU001", non_zero)
        
        # Only first and last zero should be output
        assert len(result) == 3
        assert result[0]["timestamp"] == 1  # First zero
        assert result[1]["timestamp"] == 3  # Last zero
        assert result[2] == non_zero

    def test_zero_sequence_with_identical_first_and_last(self, compressor):
        """Test zero sequence where first and last are the same (length 1)."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 100, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        # Only one zero record should be output (first == last)
        assert len(result) == 2
        assert result[0] == zero
        assert result[1] == non_zero

    def test_multiple_zero_sequences_different_sources(self, compressor):
        """Test multiple interleaved zero sequences on different sources."""
        zero_gpu1_1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        zero_gpu2_1 = {"source_id": "GPU002", "value_bits": 0, "timestamp": 1}
        zero_gpu1_2 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 2}
        non_zero_gpu1 = {"source_id": "GPU001", "value_bits": 5, "timestamp": 3}
        
        compressor.filter("GPU001", zero_gpu1_1)
        compressor.filter("GPU002", zero_gpu2_1)
        compressor.filter("GPU001", zero_gpu1_2)
        result = compressor.filter("GPU001", non_zero_gpu1)
        
        # Both GPU sequences should be closed
        assert len(result) >= 2

    def test_zero_record_without_value_field_defaults_to_zero(self, compressor, record_without_value):
        """Test that missing value_bits defaults to 0."""
        result = compressor.filter("GPU001", record_without_value)
        assert result == []  # Should be treated as zero

    def test_long_zero_sequence(self, compressor):
        """Test a very long zero sequence."""
        zeros = [
            {"source_id": "GPU001", "value_bits": 0, "timestamp": i}
            for i in range(1, 101)
        ]
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 101}
        
        for zero in zeros:
            result = compressor.filter("GPU001", zero)
            assert result == []  # No output during sequence
        
        result = compressor.filter("GPU001", non_zero)
        
        # Should output first, last, and non-zero
        assert len(result) == 3
        assert result[0]["timestamp"] == 1  # First zero
        assert result[1]["timestamp"] == 100  # Last zero
        assert result[2] == non_zero


# ===== MULTIPLE SOURCE TESTS =====

class TestMultipleSources:
    """Test handling of multiple sources."""

    def test_two_independent_sources(self, compressor):
        """Test two independent sources don't interfere."""
        zero_gpu1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        zero_gpu2 = {"source_id": "GPU002", "value_bits": 0, "timestamp": 1}
        non_zero_gpu1 = {"source_id": "GPU001", "value_bits": 10, "timestamp": 2}
        non_zero_gpu2 = {"source_id": "GPU002", "value_bits": 20, "timestamp": 2}
        
        compressor.filter("GPU001", zero_gpu1)
        compressor.filter("GPU002", zero_gpu2)
        
        result1 = compressor.filter("GPU001", non_zero_gpu1)
        # GPU002's zero sequence is also closed and returned when GPU001 is processed
        result2 = compressor.filter("GPU002", non_zero_gpu2)
        
        # result1 contains: GPU001 zero, GPU002 zero, GPU001 non-zero
        assert len(result1) == 3
        # result2 contains only GPU002 non-zero (GPU002 sequence already closed)
        assert len(result2) == 1

    def test_interleaved_sources(self, compressor):
        """Test interleaved processing of multiple sources."""
        gpu1_zero1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        gpu2_zero1 = {"source_id": "GPU002", "value_bits": 0, "timestamp": 2}
        gpu1_zero2 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 3}
        gpu2_zero2 = {"source_id": "GPU002", "value_bits": 0, "timestamp": 4}
        gpu1_non_zero = {"source_id": "GPU001", "value_bits": 5, "timestamp": 5}
        
        compressor.filter("GPU001", gpu1_zero1)
        compressor.filter("GPU002", gpu2_zero1)
        compressor.filter("GPU001", gpu1_zero2)
        compressor.filter("GPU002", gpu2_zero2)
        
        result = compressor.filter("GPU001", gpu1_non_zero)
        
        # GPU002 sequence should be closed as well
        assert len(result) >= 3

    def test_many_sources(self, compressor):
        """Test handling of many sources."""
        sources = [f"GPU{i:03d}" for i in range(20)]
        
        # Start zero sequences for all
        for source in sources:
            zero = {"source_id": source, "value_bits": 0, "timestamp": 1}
            compressor.filter(source, zero)
        
        # Verify state
        assert len(compressor.in_zero_sequence) == 20
        assert len(compressor.first_zero_record) == 20

    def test_source_switches_between_zero_and_non_zero(self, compressor):
        """Test source switching between zero and non-zero multiple times."""
        source = "GPU001"
        
        # Cycle 1: Zero sequence
        compressor.filter(source, {"source_id": source, "value_bits": 0, "timestamp": 1})
        compressor.filter(source, {"source_id": source, "value_bits": 0, "timestamp": 2})
        result1 = compressor.filter(source, {"source_id": source, "value_bits": 10, "timestamp": 3})
        
        # Cycle 2: Another zero sequence
        compressor.filter(source, {"source_id": source, "value_bits": 0, "timestamp": 4})
        compressor.filter(source, {"source_id": source, "value_bits": 0, "timestamp": 5})
        result2 = compressor.filter(source, {"source_id": source, "value_bits": 20, "timestamp": 6})
        
        assert len(result1) == 3
        assert len(result2) == 3


# ===== FLUSH_ALL TESTS =====

class TestFlushAll:
    """Test flush_all method."""

    def test_flush_all_empty(self, compressor):
        """Test flush_all on empty compressor."""
        result = compressor.flush_all()
        assert result == []

    def test_flush_all_with_open_zero_sequence(self, compressor):
        """Test flush_all with open zero sequence."""
        zero1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        zero2 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 2}
        
        compressor.filter("GPU001", zero1)
        compressor.filter("GPU001", zero2)
        
        result = compressor.flush_all()
        
        assert len(result) == 2
        assert result[0]["timestamp"] == 1
        assert result[1]["timestamp"] == 2

    def test_flush_all_clears_state(self, compressor):
        """Test that flush_all clears all state."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        compressor.filter("GPU001", zero)
        
        compressor.flush_all()
        
        assert compressor.in_zero_sequence == {}
        assert compressor.first_zero_record == {}
        assert compressor.last_zero_record == {}

    def test_flush_all_with_multiple_sources(self, compressor):
        """Test flush_all with multiple open sequences."""
        gpu1_zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        gpu2_zero = {"source_id": "GPU002", "value_bits": 0, "timestamp": 2}
        gpu3_zero = {"source_id": "GPU003", "value_bits": 0, "timestamp": 3}
        
        compressor.filter("GPU001", gpu1_zero)
        compressor.filter("GPU002", gpu2_zero)
        compressor.filter("GPU003", gpu3_zero)
        
        result = compressor.flush_all()
        
        assert len(result) == 3
        assert compressor.in_zero_sequence == {}

    def test_flush_all_after_non_zero_record(self, compressor):
        """Test flush_all after processing non-zero record."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 5, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        compressor.filter("GPU001", non_zero)
        
        # All sequences should be closed
        result = compressor.flush_all()
        assert result == []

    def test_flush_all_single_zero(self, compressor):
        """Test flush_all with single zero record."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        compressor.filter("GPU001", zero)
        
        result = compressor.flush_all()
        
        assert len(result) == 1
        assert result[0] == zero

    def test_flush_all_with_long_sequences(self, compressor):
        """Test flush_all with multiple long sequences."""
        for i in range(10):
            for j in range(5):
                zero = {"source_id": f"GPU{i}", "value_bits": 0, "timestamp": j}
                compressor.filter(f"GPU{i}", zero)
        
        result = compressor.flush_all()
        
        # Should have first and last from each of 10 sources
        assert len(result) == 20


# ===== EDGE CASE TESTS =====

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_value_exactly_zero(self, compressor):
        """Test that value == 0 exactly is treated as zero."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2
        assert result[0]["value_bits"] == 0

    def test_value_negative_not_treated_as_zero(self, compressor):
        """Test that negative values are not treated as zero."""
        negative = {"source_id": "GPU001", "value_bits": -1, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 2}
        
        # Negative should NOT be treated as zero, so it should output immediately
        result1 = compressor.filter("GPU001", negative)
        result2 = compressor.filter("GPU001", non_zero)
        
        assert len(result1) == 1
        assert result1[0]["value_bits"] == -1

    def test_value_large_number(self, compressor):
        """Test with very large value."""
        large = {"source_id": "GPU001", "value_bits": 2**63 - 1, "timestamp": 1}
        result = compressor.filter("GPU001", large)
        
        assert result == [large]

    def test_value_float_as_zero(self, compressor):
        """Test float 0.0 as value."""
        zero_float = {"source_id": "GPU001", "value_bits": 0.0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 2}
        
        compressor.filter("GPU001", zero_float)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2

    def test_empty_source_id(self, compressor):
        """Test with empty source_id."""
        zero = {"source_id": "", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "", "value_bits": 1, "timestamp": 2}
        
        compressor.filter("", zero)
        result = compressor.filter("", non_zero)
        
        assert len(result) == 2

    def test_none_source_id(self, compressor):
        """Test with None as source_id."""
        zero = {"source_id": None, "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": None, "value_bits": 1, "timestamp": 2}
        
        compressor.filter(None, zero)
        result = compressor.filter(None, non_zero)
        
        assert len(result) == 2

    def test_numeric_source_id(self, compressor):
        """Test with numeric source_id."""
        zero = {"source_id": 123, "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": 123, "value_bits": 1, "timestamp": 2}
        
        compressor.filter(123, zero)
        result = compressor.filter(123, non_zero)
        
        assert len(result) == 2

    def test_record_with_extra_fields(self, compressor):
        """Test records with additional fields."""
        zero = {
            "source_id": "GPU001",
            "value_bits": 0,
            "timestamp": 1,
            "extra_field_1": "data",
            "extra_field_2": 123,
            "nested": {"key": "value"}
        }
        non_zero = {
            "source_id": "GPU001",
            "value_bits": 1,
            "timestamp": 2,
            "extra_field_1": "data2"
        }
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2
        assert result[0] == zero

    def test_record_missing_source_id(self, compressor):
        """Test record without source_id field."""
        record_no_source = {"value_bits": 0, "timestamp": 1}
        
        # Should handle gracefully with default None or similar
        # Behavior depends on filter implementation
        try:
            result = compressor.filter(None, record_no_source)
            # If it doesn't raise, it should be handled somehow
        except (KeyError, TypeError):
            # It's acceptable to raise an error for missing source_id
            pass

    def test_zero_and_non_zero_same_timestamp(self, compressor):
        """Test zero and non-zero records with same timestamp."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 100}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 100}
        
        compressor.filter("GPU001", zero)
        result = compressor.filter("GPU001", non_zero)
        
        assert len(result) == 2

    def test_alternating_zero_and_non_zero(self, compressor):
        """Test alternating between zero and non-zero."""
        records = [
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 1},
            {"source_id": "GPU001", "value_bits": 1, "timestamp": 2},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 3},
            {"source_id": "GPU001", "value_bits": 2, "timestamp": 4},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 5},
        ]
        
        results = []
        for record in records:
            result = compressor.filter("GPU001", record)
            results.extend(result)
        
        # Should have non-zero records and sequence boundaries
        assert len(results) >= 3


# ===== STATE TRACKING TESTS =====

class TestStateTracking:
    """Test internal state tracking."""

    def test_in_zero_sequence_flag(self, compressor):
        """Test in_zero_sequence flag tracking."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        assert compressor.in_zero_sequence["GPU001"] is True
        
        compressor.filter("GPU001", non_zero)
        assert compressor.in_zero_sequence["GPU001"] is False

    def test_first_zero_record_stored(self, compressor):
        """Test that first zero record is stored."""
        zero1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        zero2 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 2}
        
        compressor.filter("GPU001", zero1)
        assert compressor.first_zero_record["GPU001"] == zero1
        
        compressor.filter("GPU001", zero2)
        # First should not change
        assert compressor.first_zero_record["GPU001"] == zero1

    def test_last_zero_record_updated(self, compressor):
        """Test that last zero record is updated."""
        zero1 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        zero2 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 2}
        zero3 = {"source_id": "GPU001", "value_bits": 0, "timestamp": 3}
        
        compressor.filter("GPU001", zero1)
        compressor.filter("GPU001", zero2)
        assert compressor.last_zero_record["GPU001"] == zero2
        
        compressor.filter("GPU001", zero3)
        assert compressor.last_zero_record["GPU001"] == zero3

    def test_records_cleared_after_non_zero(self, compressor):
        """Test that stored records are cleared after non-zero."""
        zero = {"source_id": "GPU001", "value_bits": 0, "timestamp": 1}
        non_zero = {"source_id": "GPU001", "value_bits": 1, "timestamp": 2}
        
        compressor.filter("GPU001", zero)
        assert "GPU001" in compressor.first_zero_record
        
        compressor.filter("GPU001", non_zero)
        assert "GPU001" not in compressor.first_zero_record
        assert "GPU001" not in compressor.last_zero_record


# ===== INTEGRATION TESTS =====

class TestIntegration:
    """Integration tests with realistic scenarios."""

    def test_realistic_telemetry_stream(self, compressor):
        """Test realistic telemetry data stream."""
        stream = [
            {"source_id": "GPU001", "value_bits": 100, "timestamp": 1},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 2},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 3},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 4},
            {"source_id": "GPU001", "value_bits": 50, "timestamp": 5},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 6},
            {"source_id": "GPU001", "value_bits": 75, "timestamp": 7},
        ]
        
        output = []
        for record in stream:
            output.extend(compressor.filter("GPU001", record))
        
        # Flush remaining
        output.extend(compressor.flush_all())
        
        # Should have non-zero values and sequence boundaries
        assert len(output) > 0
        assert any(r["value_bits"] != 0 for r in output)

    def test_multiple_gpus_realistic(self, compressor):
        """Test multiple GPUs with realistic data."""
        gpu_streams = {
            "GPU001": [0, 0, 0, 100, 0, 0, 50],
            "GPU002": [50, 0, 0, 0, 0, 100, 0],
            "GPU003": [0, 0, 75, 0, 0, 0, 0],
        }
        
        output = []
        for timestamp in range(7):
            for gpu_id, values in gpu_streams.items():
                record = {
                    "source_id": gpu_id,
                    "value_bits": values[timestamp],
                    "timestamp": timestamp
                }
                output.extend(compressor.filter(gpu_id, record))
        
        output.extend(compressor.flush_all())
        
        assert len(output) > 0

    def test_batch_processing_with_flush(self, compressor):
        """Test batch processing pattern."""
        batch1 = [
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 1},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 2},
        ]
        batch2 = [
            {"source_id": "GPU001", "value_bits": 100, "timestamp": 3},
        ]
        batch3 = [
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 4},
            {"source_id": "GPU001", "value_bits": 0, "timestamp": 5},
        ]
        
        output = []
        
        # Process batch 1
        for record in batch1:
            output.extend(compressor.filter("GPU001", record))
        
        # Process batch 2
        for record in batch2:
            output.extend(compressor.filter("GPU001", record))
        
        # Process batch 3
        for record in batch3:
            output.extend(compressor.filter("GPU001", record))
        
        # Flush at end
        output.extend(compressor.flush_all())
        
        assert len(output) >= 5

    def test_rapid_fire_updates(self, compressor):
        """Test rapid fire updates."""
        for i in range(1000):
            record = {
                "source_id": "GPU001",
                "value_bits": i % 2,  # Alternate between 0 and 1
                "timestamp": i
            }
            compressor.filter("GPU001", record)
        
        output = compressor.flush_all()
        # Should have handled all updates without error
        assert True  # If we get here, no exceptions


# ===== OUTPUT CONSISTENCY TESTS =====

class TestOutputConsistency:
    """Test output consistency and correctness."""

    def test_output_includes_all_non_zero(self, compressor):
        """Test that all non-zero records appear in output."""
        non_zeros = [10, 20, 30, 40, 50]
        records = []
        for i, value in enumerate(non_zeros):
            records.append({"source_id": "GPU001", "value_bits": value, "timestamp": i})
        
        # Intersperse with zeros
        full_sequence = []
        for i, value in enumerate(non_zeros):
            full_sequence.append({"source_id": "GPU001", "value_bits": 0, "timestamp": i*2})
            full_sequence.append(records[i])
        
        output = []
        for record in full_sequence:
            output.extend(compressor.filter("GPU001", record))
        
        output.extend(compressor.flush_all())
        
        # All non-zero values should be in output
        output_values = [r["value_bits"] for r in output]
        for val in non_zeros:
            assert val in output_values

    def test_record_identity_preserved(self, compressor):
        """Test that record objects are preserved exactly."""
        original_record = {
            "source_id": "GPU001",
            "value_bits": 42,
            "timestamp": 100,
            "metadata": {"key": "value"},
            "extra": [1, 2, 3]
        }
        
        result = compressor.filter("GPU001", original_record)
        
        assert result[0] == original_record
        assert result[0] is original_record  # Same object reference

    def test_output_order_preserved(self, compressor):
        """Test that output order reflects input order."""
        records = [
            {"source_id": "GPU001", "value_bits": 1, "timestamp": 1},
            {"source_id": "GPU002", "value_bits": 2, "timestamp": 2},
            {"source_id": "GPU003", "value_bits": 3, "timestamp": 3},
        ]
        
        output = []
        for record in records:
            output.extend(compressor.filter(record["source_id"], record))
        
        assert len(output) == 3
        for i, record in enumerate(records):
            assert record in output


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
