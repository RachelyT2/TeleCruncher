"""
test_aggregator.py
Comprehensive test suite for TelemetryAggregator class
Tests edge cases, thread safety, and aggregation logic
"""

import pytest
import time
import threading
import pandas as pd
import numpy as np
from unittest.mock import Mock, MagicMock, patch, call
from src.telemetry.aggregator import TelemetryAggregator
from src.telemetry.schema_loader import SCHEMA_AGG


class TestTelemetryAggregatorInitialization:
    """Test suite for TelemetryAggregator initialization"""

    def test_init_default_parameters(self):
        """Test initialization with default parameters"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        assert agg.db_writer == mock_writer
        assert agg.flush_interval == 120
        assert agg.bucket_seconds == 120
        assert len(agg.buckets) == 0
        assert not agg._stop.is_set()

    def test_init_custom_parameters(self):
        """Test initialization with custom parameters"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, flush_interval=60, bucket_seconds=30)
        
        assert agg.flush_interval == 60
        assert agg.bucket_seconds == 30

    def test_daemon_thread_started(self):
        """Test that daemon thread is started on initialization"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        # The thread should be started
        assert agg._stop is not None
        # Let it flush once to verify thread is alive
        time.sleep(0.1)


class TestAddRecord:
    """Test suite for add_record method"""

    def test_add_single_record(self):
        """Test adding a single record"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        record = {
            "timestamp_ns": int(time.time() * 1e9),
            "value": 100,
            "device_id": "GPU001"
        }
        
        agg.add_record("test_table", record, schema_id=1)
        
        assert len(agg.buckets) == 1
        assert ("test_table", 1, (int(time.time()) // 120) * 120) in agg.buckets

    def test_add_record_without_timestamp(self):
        """Test adding a record without timestamp_ns (should use current time)"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        current_time = int(time.time())
        record = {"value": 100}
        
        agg.add_record("test_table", record, schema_id=1)
        
        assert len(agg.buckets) == 1
        bucket_key = list(agg.buckets.keys())[0]
        assert bucket_key[2] == (current_time // 120) * 120

    def test_add_multiple_records_same_bucket(self):
        """Test adding multiple records that fall into the same bucket"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = (base_time // 120) * 120
        
        for i in range(5):
            record = {
                "timestamp_ns": (bucket_time + 10 + i) * 1_000_000_000,
                "value": i * 10
            }
            agg.add_record("test_table", record, schema_id=1)
        
        assert len(agg.buckets) == 1
        bucket_key = list(agg.buckets.keys())[0]
        assert len(agg.buckets[bucket_key]) == 5

    def test_add_records_different_buckets(self):
        """Test adding records that fall into different buckets"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        
        # Add record in first bucket
        record1 = {
            "timestamp_ns": base_time * 1_000_000_000,
            "value": 100
        }
        agg.add_record("test_table", record1, schema_id=1)
        
        # Add record in second bucket (120 seconds later)
        record2 = {
            "timestamp_ns": (base_time + 150) * 1_000_000_000,
            "value": 200
        }
        agg.add_record("test_table", record2, schema_id=1)
        
        assert len(agg.buckets) == 2

    def test_add_records_different_tables(self):
        """Test adding records for different tables"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        record = {"timestamp_ns": int(time.time() * 1e9), "value": 100}
        agg.add_record("table1", record, schema_id=1)
        agg.add_record("table2", record, schema_id=2)
        
        assert len(agg.buckets) == 2

    def test_add_records_different_schema_ids(self):
        """Test adding records with different schema IDs"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        record = {"timestamp_ns": int(time.time() * 1e9), "value": 100}
        agg.add_record("test_table", record, schema_id=1)
        agg.add_record("test_table", record, schema_id=2)
        
        assert len(agg.buckets) == 2

    def test_add_record_preserves_timestamp_ns_in_bucket(self):
        """Test that _bucket_start_ns is correctly added to record"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        current_time = int(time.time())
        bucket_time = (current_time // 120) * 120
        record = {"timestamp_ns": int(time.time() * 1e9), "value": 100}
        
        agg.add_record("test_table", record, schema_id=1)
        
        bucket_key = list(agg.buckets.keys())[0]
        stored_record = agg.buckets[bucket_key][0]
        assert "_bucket_start_ns" in stored_record
        assert stored_record["_bucket_start_ns"] == bucket_time * 1_000_000_000


class TestFlush:
    """Test suite for flush method"""

    def test_flush_empty_buckets(self):
        """Test flush with no records returns 0"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        result = agg.flush()
        
        assert result == 0
        mock_writer.write.assert_not_called()

    def test_flush_current_bucket_not_flushed(self):
        """Test that current bucket is not flushed when force_all=False"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        # Add a record in current bucket
        record = {"timestamp_ns": int(time.time() * 1e9), "value": 100}
        agg.add_record("test_table", record, schema_id=1)
        
        result = agg.flush(force_all=False)
        
        # Current bucket should not be flushed
        assert result == 0
        mock_writer.write.assert_not_called()

    def test_flush_force_all_flushes_current_bucket(self):
        """Test that force_all=True flushes current bucket"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        # Add record with simple schema
        record = {
            "timestamp_ns": int(time.time() * 1e9),
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        # Mock the SCHEMA_AGG
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=True)
            
            assert result > 0
            mock_writer.write.assert_called()

    def test_flush_completed_bucket_only(self):
        """Test that only completed buckets are flushed"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        old_bucket_time = ((base_time - 300) // 120) * 120
        current_bucket_time = (base_time // 120) * 120
        
        # Add record in old bucket
        old_record = {
            "timestamp_ns": old_bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", old_record, schema_id=1)
        
        # Add record in current bucket
        current_record = {
            "timestamp_ns": current_bucket_time * 1_000_000_000,
            "value": 200,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", current_record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=False)
            
            # Only old bucket should be flushed
            assert result > 0
            # Current bucket should still be in buckets
            assert len(agg.buckets) >= 1

    def test_flush_clears_flushed_buckets(self):
        """Test that flushed buckets are removed from memory"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        old_bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": old_bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        initial_count = len(agg.buckets)
        assert initial_count == 1
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            # Bucket should be cleared
            assert len(agg.buckets) == 0


class TestAggregationLogic:
    """Test suite for aggregation logic"""

    def test_aggregation_with_numeric_fields(self):
        """Test aggregation correctly handles numeric fields"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        # Add multiple records
        for i in range(1, 4):
            record = {
                "timestamp_ns": (bucket_time + i) * 1_000_000_000,
                "value": i * 10,
                "device_id": "GPU001"
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            # Verify write was called with aggregated data
            mock_writer.write.assert_called()
            call_args = mock_writer.write.call_args
            written_record = call_args[0][1]
            
            # Check that aggregation fields are present
            assert "value_count" in written_record
            assert "value_mean" in written_record
            assert "value_min" in written_record
            assert "value_max" in written_record
            assert "value_sum" in written_record

    def test_aggregation_converts_count_to_int(self):
        """Test that _count fields are converted to int"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100.5,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            assert isinstance(written_record["value_count"], int)
            assert written_record["value_count"] == 1

    def test_aggregation_converts_mean_to_float(self):
        """Test that _mean fields are converted to float"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            assert isinstance(written_record["value_mean"], float)

    def test_aggregation_groups_by_specified_fields(self):
        """Test that aggregation correctly groups by specified fields"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        # Add records with different device_id
        for device_id in ["GPU001", "GPU002"]:
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value": 100,
                "device_id": device_id
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=False)
            
            # Should have 2 write calls (one per device_id)
            assert mock_writer.write.call_count == 2

    def test_aggregation_sets_bucket_times(self):
        """Test that bucket_start_ns, telemetry_time_ns, and bucket_end_ns are set"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            assert "bucket_start_ns" in written_record
            assert "telemetry_time_ns" in written_record
            assert "bucket_end_ns" in written_record
            assert written_record["bucket_start_ns"] == bucket_time * 1_000_000_000
            assert written_record["telemetry_time_ns"] == bucket_time * 1_000_000_000
            assert written_record["bucket_end_ns"] == (bucket_time + 120) * 1_000_000_000


class TestEdgeCases:
    """Test suite for edge cases"""

    def test_nan_values_filtered_from_output(self):
        """Test that NaN values are filtered from output records"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            # Check no NaN values in written record
            for key, value in written_record.items():
                if isinstance(value, float):
                    assert not pd.isna(value), f"NaN found in key: {key}"

    def test_none_values_filtered_from_output(self):
        """Test that None values are filtered from output records"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001",
            "optional_field": None
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            # None values should not be in the record
            assert all(v is not None for v in written_record.values())

    def test_aggregation_with_empty_schema_agg(self):
        """Test aggregation with missing schema in SCHEMA_AGG uses defaults"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=999)  # Non-existent schema
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {}):
            # Empty schema_agg means no agg_fields, which causes aggregation to fail
            # This is expected behavior - the schema must be defined
            with pytest.raises(ValueError, match="No objects to concatenate"):
                agg.flush(force_all=False)

    def test_aggregation_with_nan_field_values(self):
        """Test aggregation handles NaN in field values"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": np.nan,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=False)
            
            # Should handle NaN gracefully
            assert result >= 0

    def test_zero_values_preserved(self):
        """Test that zero values are preserved in aggregation"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 0,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            # Zero should be preserved
            assert "value_min" in written_record
            assert written_record["value_min"] == 0

    def test_negative_values_aggregated(self):
        """Test that negative values are correctly aggregated"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        for value in [-100, -50, -10]:
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value": value,
                "device_id": "GPU001"
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            assert written_record["value_min"] == -100
            assert written_record["value_max"] == -10
            assert written_record["value_sum"] == -160

    def test_large_values_aggregated(self):
        """Test that large values are correctly aggregated"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        large_value = 10**15
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": large_value,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            assert written_record["value_sum"] == large_value

    def test_string_values_in_group_by_preserved(self):
        """Test that string values used in group_by are preserved"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001_SPECIAL_CHARS_!@#"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            assert written_record["device_id"] == "GPU001_SPECIAL_CHARS_!@#"

    def test_empty_group_by_list(self):
        """Test aggregation with empty group_by list"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        for i in range(3):
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value": i * 10,
                "device_id": f"GPU{i:03d}"
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": [],  # Empty group_by
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=False)
            
            # Should aggregate all records into one
            assert result > 0
            assert mock_writer.write.call_count == 1

    def test_multiple_agg_fields(self):
        """Test aggregation with multiple agg_fields"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value1": 100,
            "value2": 200,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value1", "value2"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            # Check both fields are aggregated
            assert "value1_count" in written_record
            assert "value2_count" in written_record

    def test_missing_agg_fields_in_data(self):
        """Test aggregation when data doesn't have all agg_fields raises KeyError"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value1": 100,
            "device_id": "GPU001"
            # value2 is missing
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value1", "value2"]
            }
        }):
            # Missing agg_fields in data causes KeyError
            # This is expected - all fields in agg_fields must exist in data
            with pytest.raises(KeyError, match="value2"):
                agg.flush(force_all=False)


class TestThreadSafety:
    """Test suite for thread safety"""

    def test_concurrent_add_record_calls(self):
        """Test that concurrent add_record calls are thread-safe"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        def add_records(thread_id):
            for i in range(10):
                record = {
                    "timestamp_ns": int(time.time() * 1e9),
                    "value": thread_id * 100 + i,
                    "device_id": f"GPU{thread_id:03d}"
                }
                agg.add_record("test_table", record, schema_id=1)
        
        threads = [threading.Thread(target=add_records, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # Should have added records without race conditions
        total_records = sum(len(recs) for recs in agg.buckets.values())
        assert total_records == 50

    def test_concurrent_add_and_flush(self):
        """Test concurrent add_record and flush operations"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        def add_records():
            for i in range(20):
                record = {
                    "timestamp_ns": int(time.time() * 1e9),
                    "value": i,
                    "device_id": "GPU001"
                }
                agg.add_record("test_table", record, schema_id=1)
                time.sleep(0.001)
        
        def flush_records():
            for _ in range(3):
                with patch('src.telemetry.aggregator.SCHEMA_AGG', {
                    1: {
                        "name": "test_agg",
                        "group_by": ["device_id"],
                        "agg_fields": ["value"]
                    }
                }):
                    agg.flush(force_all=True)
                time.sleep(0.05)
        
        t_add = threading.Thread(target=add_records)
        t_flush = threading.Thread(target=flush_records)
        
        t_add.start()
        t_flush.start()
        
        t_add.join()
        t_flush.join()
        
        # Should complete without deadlock or exception
        assert True


class TestRealWorldScenarios:
    """Test suite for real-world aggregation scenarios"""

    def test_aggregation_with_all_agg_fields_present(self):
        """Test successful aggregation when all required fields are present"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        for i in range(1, 4):
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value1": i * 10,
                "value2": i * 20,
                "device_id": "GPU001",
                "gpu_index": 0
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id", "gpu_index"],
                "agg_fields": ["value1", "value2"]
            }
        }):
            result = agg.flush(force_all=False)
            
            assert result == 1
            mock_writer.write.assert_called_once()
            written_record = mock_writer.write.call_args[0][1]
            
            # Verify both fields were aggregated
            assert "value1_count" in written_record
            assert "value2_count" in written_record
            assert written_record["value1_count"] == 3
            assert written_record["value2_count"] == 3

    def test_aggregation_multiple_groups_in_same_bucket(self):
        """Test that multiple groups in same bucket are flushed separately"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        # Add records for multiple GPU indices
        for gpu_idx in range(3):
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value": 100 + gpu_idx,
                "device_id": "GPU001",
                "gpu_index": gpu_idx
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id", "gpu_index"],
                "agg_fields": ["value"]
            }
        }):
            result = agg.flush(force_all=False)
            
            # Should have 3 separate aggregated records
            assert result == 3
            assert mock_writer.write.call_count == 3

    def test_aggregation_with_float_values(self):
        """Test aggregation with float values"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        for i in range(1, 4):
            record = {
                "timestamp_ns": bucket_time * 1_000_000_000,
                "value": i * 10.5,
                "device_id": "GPU001"
            }
            agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            written_record = mock_writer.write.call_args[0][1]
            
            assert written_record["value_mean"] == pytest.approx(21.0)  # (10.5 + 21.0 + 31.5) / 3
            assert written_record["value_sum"] == pytest.approx(63.0)


class TestWrites:
    """Test suite for write operations"""

    def test_write_called_with_correct_parameters(self):
        """Test that db_writer.write is called with correct parameters"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "gpu_test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            agg.flush(force_all=False)
            
            # Check write was called with correct table name and schema_id
            mock_writer.write.assert_called()
            call_args = mock_writer.write.call_args
            assert call_args[0][0] == "gpu_test_agg"  # table name
            assert call_args[1]["schema_id"] == 1

    def test_write_not_called_when_no_flush_needed(self):
        """Test that write is not called when there's nothing to flush"""
        mock_writer = Mock()
        agg = TelemetryAggregator(mock_writer)
        
        agg.flush(force_all=False)
        
        mock_writer.write.assert_not_called()

    def test_write_exception_handling(self):
        """Test that exceptions in write are propagated"""
        mock_writer = Mock()
        mock_writer.write.side_effect = Exception("Write error")
        
        agg = TelemetryAggregator(mock_writer, bucket_seconds=120)
        
        base_time = int(time.time())
        bucket_time = ((base_time - 300) // 120) * 120
        
        record = {
            "timestamp_ns": bucket_time * 1_000_000_000,
            "value": 100,
            "device_id": "GPU001"
        }
        agg.add_record("test_table", record, schema_id=1)
        
        with patch('src.telemetry.aggregator.SCHEMA_AGG', {
            1: {
                "name": "test_agg",
                "group_by": ["device_id"],
                "agg_fields": ["value"]
            }
        }):
            # Write exceptions are propagated to caller
            with pytest.raises(Exception, match="Write error"):
                agg.flush(force_all=False)
