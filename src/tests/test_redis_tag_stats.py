"""
Comprehensive pytest unit tests for RedisTagStats class.
Tests cover normal cases and edge cases for tag frequency tracking.
Mocks Redis client to avoid external dependencies.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch, call
from typing import Dict, Any

from src.telemetry.redis_tag_stats import RedisTagStats


# ===== FIXTURES =====

@pytest.fixture
def mock_redis_client():
    """Create a mock Redis client."""
    return Mock()


@pytest.fixture
def mock_schema_metadata():
    """Create mock schema metadata."""
    return {
        1: {
            "tags": ["device_id", "gpu_index", "metric_id"],
            "fields": ["value_bits"]
        },
        2: {
            "tags": ["device_id_ascii", "gpu_index", "scope"],
            "fields": ["l1_hits", "l1_misses"]
        },
        5: {
            "tags": ["device_id_ascii", "gpu_index", "scope", "metric_id"],
            "fields": ["value_bits"]
        }
    }


@pytest.fixture
def sample_telemetry_data():
    """Create sample telemetry data."""
    return {
        "device_id": "GPU001",
        "gpu_index": 0,
        "metric_id": 1,
        "value_bits": 42,
        "timestamp": 1234567890
    }


@pytest.fixture
def sample_telemetry_with_none():
    """Create sample telemetry data with None values."""
    return {
        "device_id": "GPU001",
        "gpu_index": None,
        "metric_id": 1,
        "value_bits": 42
    }


# ===== BASIC FUNCTIONALITY TESTS =====

class TestUpdateTagFrequencies:
    """Test the update_tag_frequencies static method."""

    def test_update_with_valid_schema_and_data(self, mock_redis_client, mock_schema_metadata, sample_telemetry_data):
        """Test updating tag frequencies with valid schema and telemetry data."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, sample_telemetry_data)

        # Verify hincrby was called for each tag
        assert mock_redis_client.hincrby.call_count == 3
        
        # Verify calls
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:device_id", "GPU001", 1)
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:gpu_index", "0", 1)
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:metric_id", "1", 1)

    def test_update_with_unknown_schema_id(self, mock_redis_client, mock_schema_metadata):
        """Test that unknown schema_id is gracefully skipped."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "gpu_index": 0}
                RedisTagStats.update_tag_frequencies(999, telemetry)

        # No Redis calls should be made
        mock_redis_client.hincrby.assert_not_called()

    def test_update_with_empty_tags_list(self, mock_redis_client):
        """Test updating when schema has no tags."""
        mock_schema_metadata = {1: {"tags": [], "fields": []}}
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001"}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # No Redis calls should be made
        mock_redis_client.hincrby.assert_not_called()

    def test_update_with_single_tag(self, mock_redis_client):
        """Test updating with a single tag."""
        mock_schema_metadata = {
            1: {"tags": ["device_id"], "fields": ["value"]}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "value": 100}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:device_id", "GPU001", 1)

    def test_update_with_multiple_tags(self, mock_redis_client):
        """Test updating with multiple tags."""
        mock_schema_metadata = {
            5: {
                "tags": ["device_id_ascii", "gpu_index", "scope", "metric_id", "block_id"],
                "fields": ["value_bits"]
            }
        }
        telemetry = {
            "device_id_ascii": "GPU001",
            "gpu_index": 0,
            "scope": "DEVICE",
            "metric_id": 5,
            "block_id": 10,
            "value_bits": 42
        }
        
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(5, telemetry)

        assert mock_redis_client.hincrby.call_count == 5


# ===== EDGE CASE TESTS =====

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_update_with_none_value_in_telemetry(self, mock_redis_client, mock_schema_metadata):
        """Test that None values are skipped."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {
                    "device_id": "GPU001",
                    "gpu_index": None,  # This should be skipped
                    "metric_id": 1
                }
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # Should only call for device_id and metric_id (not gpu_index)
        assert mock_redis_client.hincrby.call_count == 2
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:device_id", "GPU001", 1)
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:metric_id", "1", 1)

    def test_update_with_missing_tag_in_telemetry(self, mock_redis_client, mock_schema_metadata):
        """Test when telemetry is missing a tag field."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {
                    "device_id": "GPU001",
                    # gpu_index is missing
                    "metric_id": 1
                }
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # Should skip missing gpu_index and only process device_id and metric_id
        assert mock_redis_client.hincrby.call_count == 2

    def test_update_with_all_none_values(self, mock_redis_client, mock_schema_metadata):
        """Test when all tag values are None."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {
                    "device_id": None,
                    "gpu_index": None,
                    "metric_id": None
                }
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # No Redis calls should be made
        mock_redis_client.hincrby.assert_not_called()

    def test_update_with_empty_telemetry(self, mock_redis_client, mock_schema_metadata):
        """Test with empty telemetry dictionary."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, {})

        # No Redis calls should be made
        mock_redis_client.hincrby.assert_not_called()

    def test_update_with_zero_values(self, mock_redis_client):
        """Test that zero values are properly handled."""
        mock_schema_metadata = {
            1: {"tags": ["device_id", "gpu_index"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "gpu_index": 0}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # Zero should be treated as valid value
        mock_redis_client.hincrby.assert_any_call("schema:1:tag:gpu_index", "0", 1)

    def test_update_with_negative_values(self, mock_redis_client):
        """Test that negative values are properly handled."""
        mock_schema_metadata = {
            1: {"tags": ["value"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"value": -42}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:value", "-42", 1)

    def test_update_with_large_integer_values(self, mock_redis_client):
        """Test with very large integer values."""
        mock_schema_metadata = {
            1: {"tags": ["big_value"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                large_value = 2**63 - 1
                telemetry = {"big_value": large_value}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:big_value", str(large_value), 1)

    def test_update_with_float_values(self, mock_redis_client):
        """Test with float values (should be converted to string)."""
        mock_schema_metadata = {
            1: {"tags": ["float_value"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"float_value": 3.14159}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:float_value", "3.14159", 1)

    def test_update_with_string_values(self, mock_redis_client):
        """Test with string values."""
        mock_schema_metadata = {
            1: {"tags": ["device_id"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU_DEVICE_001"}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:device_id", "GPU_DEVICE_001", 1)

    def test_update_with_special_characters_in_values(self, mock_redis_client):
        """Test with special characters in tag values."""
        mock_schema_metadata = {
            1: {"tags": ["device_id"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                special_value = "GPU:001/TEST-DEVICE@123"
                telemetry = {"device_id": special_value}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:device_id", special_value, 1)

    def test_update_with_boolean_values(self, mock_redis_client):
        """Test with boolean values."""
        mock_schema_metadata = {
            1: {"tags": ["is_active"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"is_active": True}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:is_active", "True", 1)

    def test_update_with_false_boolean(self, mock_redis_client):
        """Test with False boolean value."""
        mock_schema_metadata = {
            1: {"tags": ["is_active"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"is_active": False}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:1:tag:is_active", "False", 1)


# ===== REDIS KEY FORMAT TESTS =====

class TestRedisKeyFormat:
    """Test Redis key naming conventions."""

    def test_redis_key_format(self, mock_redis_client, mock_schema_metadata):
        """Test that Redis keys follow the correct format."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "gpu_index": 0, "metric_id": 1}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # Verify key format
        calls = mock_redis_client.hincrby.call_args_list
        for call_obj in calls:
            key = call_obj[0][0]
            assert key.startswith("schema:1:tag:")

    def test_redis_key_format_different_schemas(self, mock_redis_client, mock_schema_metadata):
        """Test Redis key format for different schema IDs."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                # Update for schema 1
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})
                
                # Update for schema 2
                RedisTagStats.update_tag_frequencies(2, {"device_id_ascii": "GPU002"})

        calls = mock_redis_client.hincrby.call_args_list
        assert any("schema:1:tag:" in str(call) for call in calls)
        assert any("schema:2:tag:" in str(call) for call in calls)

    def test_redis_key_contains_tag_name(self, mock_redis_client):
        """Test that Redis key contains the tag name."""
        mock_schema_metadata = {
            1: {"tags": ["device_id", "gpu_index"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "gpu_index": 0}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        calls = mock_redis_client.hincrby.call_args_list
        keys = [call[0][0] for call in calls]
        assert "schema:1:tag:device_id" in keys
        assert "schema:1:tag:gpu_index" in keys


# ===== VALUE CONVERSION TESTS =====

class TestValueConversion:
    """Test value conversion to strings for Redis."""

    def test_value_converted_to_string(self, mock_redis_client, mock_schema_metadata):
        """Test that values are converted to strings."""
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001", "gpu_index": 0, "metric_id": 1}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        calls = mock_redis_client.hincrby.call_args_list
        for call_obj in calls:
            value = call_obj[0][1]
            assert isinstance(value, str)

    def test_numeric_values_converted_to_string(self, mock_redis_client):
        """Test that numeric values are properly converted to strings."""
        mock_schema_metadata = {
            1: {"tags": ["count"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"count": 42}
                RedisTagStats.update_tag_frequencies(1, telemetry)

        mock_redis_client.hincrby.assert_called_once()
        call_args = mock_redis_client.hincrby.call_args[0]
        value = call_args[1]
        assert value == "42"
        assert isinstance(value, str)


# ===== SCHEMA ID TESTS =====

class TestSchemaIDHandling:
    """Test handling of various schema IDs."""

    def test_schema_id_zero(self, mock_redis_client):
        """Test with schema_id of 0."""
        mock_schema_metadata = {
            0: {"tags": ["device_id"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001"}
                RedisTagStats.update_tag_frequencies(0, telemetry)

        mock_redis_client.hincrby.assert_called_once_with("schema:0:tag:device_id", "GPU001", 1)

    def test_schema_id_negative(self, mock_redis_client):
        """Test with negative schema_id."""
        mock_schema_metadata = {}
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001"}
                RedisTagStats.update_tag_frequencies(-1, telemetry)

        # Should be skipped (not in SCHEMA_METADATA)
        mock_redis_client.hincrby.assert_not_called()

    def test_schema_id_large_integer(self, mock_redis_client):
        """Test with large schema_id."""
        large_id = 999999
        mock_schema_metadata = {
            large_id: {"tags": ["device_id"], "fields": []}
        }
        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                telemetry = {"device_id": "GPU001"}
                RedisTagStats.update_tag_frequencies(large_id, telemetry)

        mock_redis_client.hincrby.assert_called_once()


# ===== GET TAG FREQUENCIES TESTS =====

class TestGetTagFrequencies:
    """Test the get_tag_frequencies static method."""

    def test_get_tag_frequencies_basic(self, mock_redis_client):
        """Test basic get_tag_frequencies call."""
        mock_redis_client.hgetall.return_value = {
            "GPU001": 10,
            "GPU002": 5,
            "GPU003": 3
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            result = RedisTagStats.get_tag_frequencies(1, "device_id")

        mock_redis_client.hgetall.assert_called_once_with("schema:1:tag:device_id")
        assert result == {"GPU001": 10, "GPU002": 5, "GPU003": 3}

    def test_get_tag_frequencies_empty_result(self, mock_redis_client):
        """Test get_tag_frequencies when no frequencies exist."""
        mock_redis_client.hgetall.return_value = {}

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            result = RedisTagStats.get_tag_frequencies(1, "device_id")

        assert result == {}

    def test_get_tag_frequencies_key_format(self, mock_redis_client):
        """Test that get_tag_frequencies uses correct key format."""
        mock_redis_client.hgetall.return_value = {}

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            RedisTagStats.get_tag_frequencies(5, "metric_id")

        mock_redis_client.hgetall.assert_called_once_with("schema:5:tag:metric_id")

    def test_get_tag_frequencies_different_schemas(self, mock_redis_client):
        """Test get_tag_frequencies for different schema IDs."""
        mock_redis_client.hgetall.return_value = {}

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            RedisTagStats.get_tag_frequencies(1, "tag1")
            RedisTagStats.get_tag_frequencies(2, "tag2")

        calls = mock_redis_client.hgetall.call_args_list
        assert len(calls) == 2
        assert calls[0][0][0] == "schema:1:tag:tag1"
        assert calls[1][0][0] == "schema:2:tag:tag2"

    def test_get_tag_frequencies_numeric_values_in_result(self, mock_redis_client):
        """Test that get_tag_frequencies returns numeric counts."""
        mock_redis_client.hgetall.return_value = {
            "value1": 100,
            "value2": 50,
            "value3": 25
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            result = RedisTagStats.get_tag_frequencies(1, "some_tag")

        assert isinstance(result["value1"], int)
        assert result["value1"] == 100

    def test_get_tag_frequencies_large_counts(self, mock_redis_client):
        """Test get_tag_frequencies with large count values."""
        mock_redis_client.hgetall.return_value = {
            "value1": 1000000,
            "value2": 9999999
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            result = RedisTagStats.get_tag_frequencies(1, "tag")

        assert result["value1"] == 1000000
        assert result["value2"] == 9999999


# ===== INTEGRATION TESTS =====

class TestIntegration:
    """Integration tests combining update and get operations."""

    def test_update_then_get_workflow(self, mock_redis_client, mock_schema_metadata, sample_telemetry_data):
        """Test typical workflow of updating then getting frequencies."""
        # Setup mock responses
        mock_redis_client.hgetall.return_value = {"GPU001": 1}

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                # First update
                RedisTagStats.update_tag_frequencies(1, sample_telemetry_data)
                
                # Then get frequencies
                result = RedisTagStats.get_tag_frequencies(1, "device_id")

        # Verify both operations were called
        assert mock_redis_client.hincrby.called
        assert mock_redis_client.hgetall.called

    def test_multiple_updates_same_tag(self, mock_redis_client):
        """Test multiple updates to the same tag."""
        mock_schema_metadata = {
            1: {"tags": ["device_id"], "fields": []}
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})

        assert mock_redis_client.hincrby.call_count == 3
        for call_obj in mock_redis_client.hincrby.call_args_list:
            assert call_obj[0] == ("schema:1:tag:device_id", "GPU001", 1)

    def test_multiple_updates_different_values(self, mock_redis_client):
        """Test multiple updates with different tag values."""
        mock_schema_metadata = {
            1: {"tags": ["device_id"], "fields": []}
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU002"})
                RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU003"})

        assert mock_redis_client.hincrby.call_count == 3
        calls = mock_redis_client.hincrby.call_args_list
        assert calls[0][0][1] == "GPU001"
        assert calls[1][0][1] == "GPU002"
        assert calls[2][0][1] == "GPU003"


# ===== REAL-WORLD SCENARIO TESTS =====

class TestRealWorldScenarios:
    """Test real-world usage scenarios."""

    def test_real_schema_metadata_schema_1(self, mock_redis_client):
        """Test with real schema 1 (gpu_edc_telemetry) metadata."""
        real_schema_metadata = {
            1: {
                "tags": ["schema_id", "device_id_ascii", "gpu_index", "error_category", "error_severity", "recovery_action"],
                "fields": ["memory_location", "error_count", "affected_component", "error_signature", "reserved"]
            }
        }
        
        telemetry = {
            "schema_id": 1,
            "device_id_ascii": "GPU001",
            "gpu_index": 0,
            "error_category": "ECC",
            "error_severity": "CORRECTABLE",
            "recovery_action": "NONE",
            "memory_location": 0x10000000,
            "error_count": 5
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', real_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, telemetry)

        assert mock_redis_client.hincrby.call_count == 6

    def test_real_schema_metadata_schema_5(self, mock_redis_client):
        """Test with real schema 5 (gpu_telemetry_v1) metadata."""
        real_schema_metadata = {
            5: {
                "tags": ["device_id_ascii", "gpu_index", "scope", "block_id", "thread_id", "metric_id"],
                "fields": ["value_bits"]
            }
        }
        
        telemetry = {
            "device_id_ascii": "GPU001",
            "gpu_index": 0,
            "scope": "DEVICE",
            "block_id": 0xFFFF,
            "thread_id": 0xFFFF,
            "metric_id": 1,
            "value_bits": 42
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', real_schema_metadata):
                RedisTagStats.update_tag_frequencies(5, telemetry)

        assert mock_redis_client.hincrby.call_count == 6

    def test_partial_telemetry_data(self, mock_redis_client):
        """Test with partial telemetry data (some tags missing)."""
        mock_schema_metadata = {
            1: {
                "tags": ["device_id", "gpu_index", "metric_id"],
                "fields": ["value"]
            }
        }
        
        # Only provide some of the tags
        telemetry = {
            "device_id": "GPU001",
            # gpu_index is missing
            "metric_id": 1
        }

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                RedisTagStats.update_tag_frequencies(1, telemetry)

        # Should only update for device_id and metric_id
        assert mock_redis_client.hincrby.call_count == 2


# ===== ERROR HANDLING TESTS =====

class TestErrorHandling:
    """Test error handling and resilience."""

    def test_redis_exception_not_caught(self, mock_redis_client, mock_schema_metadata):
        """Test that Redis exceptions are properly propagated."""
        mock_redis_client.hincrby.side_effect = Exception("Redis connection error")

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', mock_schema_metadata):
                with pytest.raises(Exception, match="Redis connection error"):
                    RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})

    def test_malformed_schema_metadata_no_tags_key(self, mock_redis_client):
        """Test handling of schema metadata without 'tags' key."""
        malformed_schema = {1: {"fields": ["value"]}}  # Missing 'tags'

        with patch('src.telemetry.redis_tag_stats.redis_client', mock_redis_client):
            with patch('src.telemetry.redis_tag_stats.SCHEMA_METADATA', malformed_schema):
                # This will raise an error when trying to access schema.get("tags")
                # The actual behavior depends on implementation
                try:
                    RedisTagStats.update_tag_frequencies(1, {"device_id": "GPU001"})
                except (KeyError, AttributeError):
                    pass  # Expected behavior


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
