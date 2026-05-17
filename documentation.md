---
description: |
    API documentation for modules: simulator, simulator.adaptive_sampler, simulator.frame_generator, simulator.telemetry_generator, processing, processing.alert_engine, processing.anomaly_engine, processing.event_processor, processing.interest_engine, processing.llm_extractor, storage, storage.frame_index, vlm, vlm.modal_blip, agent, agent.langchain_agent.

lang: en

classoption: oneside
geometry: margin=1in
papersize: a4

linkcolor: blue
links-as-notes: true
...


    
# Module `simulator` {#simulator}

Data generation modules for simulated drone patrols and adaptive video sampling.


    
## Sub-modules

* [simulator.adaptive_sampler](#simulator.adaptive_sampler)
* [simulator.frame_generator](#simulator.frame_generator)
* [simulator.telemetry_generator](#simulator.telemetry_generator)






    
# Module `simulator.adaptive_sampler` {#simulator.adaptive_sampler}

Motion-based adaptive frame sampler for real video files.

Samples frames at variable rates based on inter-frame motion.
High-motion segments are sampled densely, static scenes sparsely.
This reduces VLM compute cost while preserving event coverage.





    
## Classes


    
### Class `AdaptiveFrameSampler` {#simulator.adaptive_sampler.AdaptiveFrameSampler}




>     class AdaptiveFrameSampler(
>         high_motion_interval=5,
>         low_motion_interval=30,
>         motion_threshold=25.0
>     )










    
#### Methods


    
##### Method `sample_video` {#simulator.adaptive_sampler.AdaptiveFrameSampler.sample_video}




>     def sample_video(
>         self,
>         video_path: str,
>         start_time: datetime.datetime = None
>     ) ‑> List[simulator.adaptive_sampler.SampledFrame]




    
### Class `SampledFrame` {#simulator.adaptive_sampler.SampledFrame}




>     class SampledFrame(
>         frame_id: int,
>         image: numpy.ndarray,
>         timestamp: datetime.datetime,
>         motion_score: float,
>         original_frame_num: int
>     )


SampledFrame(frame_id: int, image: numpy.ndarray, timestamp: datetime.datetime, motion_score: float, original_frame_num: int)





    
#### Instance variables


    
##### Variable `frame_id` {#simulator.adaptive_sampler.SampledFrame.frame_id}



Type: `int`



    
##### Variable `image` {#simulator.adaptive_sampler.SampledFrame.image}



Type: `numpy.ndarray`



    
##### Variable `motion_score` {#simulator.adaptive_sampler.SampledFrame.motion_score}



Type: `float`



    
##### Variable `original_frame_num` {#simulator.adaptive_sampler.SampledFrame.original_frame_num}



Type: `int`



    
##### Variable `timestamp` {#simulator.adaptive_sampler.SampledFrame.timestamp}



Type: `datetime.datetime`







    
# Module `simulator.frame_generator` {#simulator.frame_generator}

Synthetic video frame generator for testing.

Creates OpenCV images with colored rectangles representing vehicles
and people at patrol locations. Supports day/night rendering.




    
## Functions


    
### Function `generate_frames` {#simulator.frame_generator.generate_frames}




>     def generate_frames(
>         timestamps: list,
>         locations: list
>     ) ‑> List[simulator.frame_generator.FrameData]


Generate one synthetic frame per (timestamp, location) pair.

Scenario selection is per-location: each location keeps its own visit
counter, and the n-th visit picks the n-th scenario tagged for that
location (modulo the number of scenarios). This makes the simulator
deterministic in the small-N regime — e.g. the first visit to
"Perimeter Fence North" reliably shows the intruder scenario, the
second reliably shows an empty fence, regardless of how many other
locations the drone visits in between.


    
## Classes


    
### Class `FrameData` {#simulator.frame_generator.FrameData}




>     class FrameData(
>         frame_id: int,
>         image: numpy.ndarray,
>         text_description: str,
>         timestamp: datetime.datetime,
>         location_name: str
>     )


FrameData(frame_id: int, image: numpy.ndarray, text_description: str, timestamp: datetime.datetime, location_name: str)





    
#### Instance variables


    
##### Variable `frame_id` {#simulator.frame_generator.FrameData.frame_id}



Type: `int`



    
##### Variable `image` {#simulator.frame_generator.FrameData.image}



Type: `numpy.ndarray`



    
##### Variable `location_name` {#simulator.frame_generator.FrameData.location_name}



Type: `str`



    
##### Variable `text_description` {#simulator.frame_generator.FrameData.text_description}



Type: `str`



    
##### Variable `timestamp` {#simulator.frame_generator.FrameData.timestamp}



Type: `datetime.datetime`







    
# Module `simulator.telemetry_generator` {#simulator.telemetry_generator}

Simulated drone telemetry data generator.

Generates realistic GPS, altitude, and battery data for a drone
patrolling fixed waypoints. Used in simulated mode for pipeline testing.




    
## Functions


    
### Function `generate_telemetry` {#simulator.telemetry_generator.generate_telemetry}




>     def generate_telemetry(
>         num_frames: int,
>         start_time: datetime.datetime = None,
>         interval_seconds: int = 30
>     )





    
## Classes


    
### Class `TelemetryData` {#simulator.telemetry_generator.TelemetryData}




>     class TelemetryData(
>         timestamp: datetime.datetime,
>         drone_lat: float,
>         drone_lon: float,
>         altitude: float,
>         battery: float,
>         location_name: str
>     )


TelemetryData(timestamp: datetime.datetime, drone_lat: float, drone_lon: float, altitude: float, battery: float, location_name: str)





    
#### Instance variables


    
##### Variable `altitude` {#simulator.telemetry_generator.TelemetryData.altitude}



Type: `float`



    
##### Variable `battery` {#simulator.telemetry_generator.TelemetryData.battery}



Type: `float`



    
##### Variable `drone_lat` {#simulator.telemetry_generator.TelemetryData.drone_lat}



Type: `float`



    
##### Variable `drone_lon` {#simulator.telemetry_generator.TelemetryData.drone_lon}



Type: `float`



    
##### Variable `location_name` {#simulator.telemetry_generator.TelemetryData.location_name}



Type: `str`



    
##### Variable `timestamp` {#simulator.telemetry_generator.TelemetryData.timestamp}



Type: `datetime.datetime`







    
# Module `processing` {#processing}

Core processing pipeline: LLM extraction, alerts, interests, anomaly detection.


    
## Sub-modules

* [processing.alert_engine](#processing.alert_engine)
* [processing.anomaly_engine](#processing.anomaly_engine)
* [processing.event_processor](#processing.event_processor)
* [processing.interest_engine](#processing.interest_engine)
* [processing.llm_extractor](#processing.llm_extractor)






    
# Module `processing.alert_engine` {#processing.alert_engine}

Minimal rule-based alert engine.

Contains only two universal security rules: after-hours person
detection and perimeter breach. All other alerting is delegated
to the InterestEngine (operator-defined) and AnomalyEngine (learned).





    
## Classes


    
### Class `Alert` {#processing.alert_engine.Alert}




>     class Alert(
>         frame_id: int,
>         source: str,
>         source_ref: str,
>         severity: str,
>         message: str,
>         timestamp: datetime.datetime,
>         location: str,
>         reasoning: str = None
>     )


Alert(frame_id: int, source: str, source_ref: str, severity: str, message: str, timestamp: datetime.datetime, location: str, reasoning: str = None)





    
#### Instance variables


    
##### Variable `frame_id` {#processing.alert_engine.Alert.frame_id}



Type: `int`



    
##### Variable `location` {#processing.alert_engine.Alert.location}



Type: `str`



    
##### Variable `message` {#processing.alert_engine.Alert.message}



Type: `str`



    
##### Variable `reasoning` {#processing.alert_engine.Alert.reasoning}



Type: `str`



    
##### Variable `severity` {#processing.alert_engine.Alert.severity}



Type: `str`



    
##### Variable `source` {#processing.alert_engine.Alert.source}



Type: `str`



    
##### Variable `source_ref` {#processing.alert_engine.Alert.source_ref}



Type: `str`



    
##### Variable `timestamp` {#processing.alert_engine.Alert.timestamp}



Type: `datetime.datetime`





    
### Class `AlertEngine` {#processing.alert_engine.AlertEngine}




>     class AlertEngine










    
#### Methods


    
##### Method `process_event` {#processing.alert_engine.AlertEngine.process_event}




>     def process_event(
>         self,
>         frame_id: int,
>         timestamp: datetime.datetime,
>         location: str,
>         entities: List[dict]
>     ) ‑> List[processing.alert_engine.Alert]






    
# Module `processing.anomaly_engine` {#processing.anomaly_engine}

Baseline anomaly detection engine.

Learns per-location, per-hour baseline patterns from patrol
observations. Flags novel entities or visual scenes that deviate
significantly from established baselines.

The novelty score combines label novelty (entities never seen
at this location/hour) and embedding novelty (visual dissimilarity
from the location's centroid embedding). Alerts fire when the
combined score exceeds a configurable threshold.

Cold-start handling: with fewer than 3 baseline samples, novelty
defaults to 0.5 (below threshold) to avoid false positives during
the first few patrols.





    
## Classes


    
### Class `AnomalyEngine` {#processing.anomaly_engine.AnomalyEngine}




>     class AnomalyEngine(
>         frame_index: storage.frame_index.FrameIndex,
>         novelty_threshold: float = 0.7
>     )










    
#### Methods


    
##### Method `check_anomalies` {#processing.anomaly_engine.AnomalyEngine.check_anomalies}




>     def check_anomalies(
>         self,
>         frame_id: int,
>         timestamp: datetime.datetime,
>         location: str,
>         entities: List[dict],
>         frame_embedding: list = None
>     ) ‑> List[processing.alert_engine.Alert]


Check for anomalies and return alerts if novelty exceeds threshold.

    
##### Method `compute_novelty` {#processing.anomaly_engine.AnomalyEngine.compute_novelty}




>     def compute_novelty(
>         self,
>         location: str,
>         timestamp: datetime.datetime,
>         entities: List[dict],
>         frame_embedding: list = None
>     ) ‑> float


Score how novel this observation is vs baseline. 0 = normal, 1 = completely new.

    
##### Method `update_baseline` {#processing.anomaly_engine.AnomalyEngine.update_baseline}




>     def update_baseline(
>         self,
>         location: str,
>         timestamp: datetime.datetime,
>         entities: List[dict],
>         frame_embedding: list = None
>     )


Update the running baseline for this location + hour.



    
# Module `processing.event_processor` {#processing.event_processor}

Central pipeline orchestrator for frame processing.

Coordinates the 7-step processing pipeline for each video frame:
1. VLM captioning + CLIP embedding (Modal GPU)
2. LLM structured entity extraction (GPT-4o-mini vision)
3. Frame persistence to SQLite
4. Entity re-identification via exact label matching
5. Rule-based alert evaluation
6. Interest-based alert matching (operator-defined)
7. Anomaly detection against learned baselines

This module is the single integration point — it imports and
orchestrates all other processing, storage, and VLM modules.





    
## Classes


    
### Class `EventProcessor` {#processing.event_processor.EventProcessor}




>     class EventProcessor(
>         db_path: str = 'frames.db',
>         use_vlm: bool = True,
>         api_key: str = None
>     )










    
#### Methods


    
##### Method `close` {#processing.event_processor.EventProcessor.close}




>     def close(
>         self
>     )




    
##### Method `get_summary` {#processing.event_processor.EventProcessor.get_summary}




>     def get_summary(
>         self
>     ) ‑> dict




    
##### Method `process_frame` {#processing.event_processor.EventProcessor.process_frame}




>     def process_frame(
>         self,
>         frame_id: int,
>         image,
>         timestamp: datetime.datetime,
>         location: str,
>         text_description: str = '',
>         drone_lat: float = None,
>         drone_lon: float = None,
>         altitude: float = None,
>         motion_score: float = None
>     ) ‑> dict




    
##### Method `process_simulated` {#processing.event_processor.EventProcessor.process_simulated}




>     def process_simulated(
>         self,
>         frames,
>         telemetry
>     ) ‑> List[dict]




    
##### Method `process_video_frames` {#processing.event_processor.EventProcessor.process_video_frames}




>     def process_video_frames(
>         self,
>         sampled_frames
>     ) ‑> List[dict]






    
# Module `processing.interest_engine` {#processing.interest_engine}

Natural-language interest matching engine.

Allows operators to define alert rules in plain English
(e.g., "person near vehicle after 10pm"). Interests are stored
with CLIP embeddings and matched against observations using
a combination of embedding similarity, keyword overlap,
and optional time/location conditions.

This is the primary extensibility mechanism — new alert types
require no code changes, only a natural-language description.





    
## Classes


    
### Class `InterestEngine` {#processing.interest_engine.InterestEngine}




>     class InterestEngine(
>         frame_index: storage.frame_index.FrameIndex
>     )










    
#### Methods


    
##### Method `check_interests` {#processing.interest_engine.InterestEngine.check_interests}




>     def check_interests(
>         self,
>         frame_id: int,
>         timestamp: datetime.datetime,
>         location: str,
>         entities: List[dict],
>         frame_embedding: list = None
>     ) ‑> List[processing.alert_engine.Alert]






    
# Module `processing.llm_extractor` {#processing.llm_extractor}

LLM-based structured entity extraction from video frames.

Uses GPT-4o-mini with vision to extract entities with open-vocabulary
labels, categories, and activities. All fields are free-form strings
assigned by the LLM. Maintains cross-frame label consistency via a
known_entities context list.





    
## Classes


    
### Class `FrameAnalysis` {#processing.llm_extractor.FrameAnalysis}




>     class FrameAnalysis(
>         **data: Any
>     )


**Usage Documentation:** 
[Models](../concepts/models.md)

A base class for creating Pydantic models.


Attributes
-----=
**```__class_vars__```**
:   The names of the class variables defined on the model.


**```__private_attributes__```**
:   Metadata about the private attributes of the model.


**```__signature__```**
:   The synthesized <code>\_\_init\_\_</code> [`Signature`][inspect.Signature] of the model.



**```__pydantic_complete__```**
:   Whether model building is completed, or if there are still undefined fields.


**```__pydantic_core_schema__```**
:   The core schema of the model.


**```__pydantic_custom_init__```**
:   Whether the model has a custom <code>\_\_init\_\_</code> function.


**```__pydantic_decorators__```**
:   Metadata containing the decorators defined on the model.
    This replaces <code>Model.\_\_validators\_\_</code> and <code>Model.\_\_root\_validators\_\_</code> from Pydantic V1.


**```__pydantic_generic_metadata__```**
:   A dictionary containing metadata about generic Pydantic models.
    The <code>origin</code> and <code>args</code> items map to the [`__origin__`][genericalias.__origin__]
    and [`__args__`][genericalias.__args__] attributes of [generic aliases][types-genericalias],
    and the <code>parameter</code> item maps to the <code>\_\_parameter\_\_</code> attribute of generic classes.


**```__pydantic_parent_namespace__```**
:   Parent namespace of the model, used for automatic rebuilding of models.


**```__pydantic_post_init__```**
:   The name of the post-init method for the model, if defined.


**```__pydantic_root_model__```**
:   Whether the model is a [`RootModel`][pydantic.root_model.RootModel].


**```__pydantic_serializer__```**
:   The `pydantic-core` <code>SchemaSerializer</code> used to dump instances of the model.


**```__pydantic_validator__```**
:   The `pydantic-core` <code>SchemaValidator</code> used to validate instances of the model.



**```__pydantic_fields__```**
:   A dictionary of field names and their corresponding [`FieldInfo`][pydantic.fields.FieldInfo] objects.


**```__pydantic_computed_fields__```**
:   A dictionary of computed field names and their corresponding [`ComputedFieldInfo`][pydantic.fields.ComputedFieldInfo] objects.



**```__pydantic_extra__```**
:   A dictionary containing extra values, if [`extra`][pydantic.config.ConfigDict.extra]
    is set to `'allow'`.


**```__pydantic_fields_set__```**
:   The names of fields explicitly set during instantiation.


**```__pydantic_private__```**
:   Values of private attributes set on the model instance.


Create a new model by parsing and validating input data from keyword arguments.

Raises [`ValidationError`][pydantic_core.ValidationError] if the input data cannot be
validated to form a valid model.

<code>self</code> is explicitly positional-only to allow <code>self</code> as a field name.


    
#### Ancestors (in MRO)

* [pydantic.main.BaseModel](#pydantic.main.BaseModel)



    
#### Class variables


    
##### Variable `entities` {#processing.llm_extractor.FrameAnalysis.entities}



Type: `List[processing.llm_extractor.ObservedEntity]`



    
##### Variable `model_config` {#processing.llm_extractor.FrameAnalysis.model_config}






    
##### Variable `scene_summary` {#processing.llm_extractor.FrameAnalysis.scene_summary}



Type: `str`






    
### Class `LLMExtractor` {#processing.llm_extractor.LLMExtractor}




>     class LLMExtractor(
>         api_key: str = None
>     )










    
#### Methods


    
##### Method `extract` {#processing.llm_extractor.LLMExtractor.extract}




>     def extract(
>         self,
>         vlm_description: str,
>         location: str = '',
>         timestamp: str = '',
>         image_bytes: bytes = None
>     ) ‑> processing.llm_extractor.FrameAnalysis




    
### Class `ObservedEntity` {#processing.llm_extractor.ObservedEntity}




>     class ObservedEntity(
>         **data: Any
>     )


**Usage Documentation:** 
[Models](../concepts/models.md)

A base class for creating Pydantic models.


Attributes
-----=
**```__class_vars__```**
:   The names of the class variables defined on the model.


**```__private_attributes__```**
:   Metadata about the private attributes of the model.


**```__signature__```**
:   The synthesized <code>\_\_init\_\_</code> [`Signature`][inspect.Signature] of the model.



**```__pydantic_complete__```**
:   Whether model building is completed, or if there are still undefined fields.


**```__pydantic_core_schema__```**
:   The core schema of the model.


**```__pydantic_custom_init__```**
:   Whether the model has a custom <code>\_\_init\_\_</code> function.


**```__pydantic_decorators__```**
:   Metadata containing the decorators defined on the model.
    This replaces <code>Model.\_\_validators\_\_</code> and <code>Model.\_\_root\_validators\_\_</code> from Pydantic V1.


**```__pydantic_generic_metadata__```**
:   A dictionary containing metadata about generic Pydantic models.
    The <code>origin</code> and <code>args</code> items map to the [`__origin__`][genericalias.__origin__]
    and [`__args__`][genericalias.__args__] attributes of [generic aliases][types-genericalias],
    and the <code>parameter</code> item maps to the <code>\_\_parameter\_\_</code> attribute of generic classes.


**```__pydantic_parent_namespace__```**
:   Parent namespace of the model, used for automatic rebuilding of models.


**```__pydantic_post_init__```**
:   The name of the post-init method for the model, if defined.


**```__pydantic_root_model__```**
:   Whether the model is a [`RootModel`][pydantic.root_model.RootModel].


**```__pydantic_serializer__```**
:   The `pydantic-core` <code>SchemaSerializer</code> used to dump instances of the model.


**```__pydantic_validator__```**
:   The `pydantic-core` <code>SchemaValidator</code> used to validate instances of the model.



**```__pydantic_fields__```**
:   A dictionary of field names and their corresponding [`FieldInfo`][pydantic.fields.FieldInfo] objects.


**```__pydantic_computed_fields__```**
:   A dictionary of computed field names and their corresponding [`ComputedFieldInfo`][pydantic.fields.ComputedFieldInfo] objects.



**```__pydantic_extra__```**
:   A dictionary containing extra values, if [`extra`][pydantic.config.ConfigDict.extra]
    is set to `'allow'`.


**```__pydantic_fields_set__```**
:   The names of fields explicitly set during instantiation.


**```__pydantic_private__```**
:   Values of private attributes set on the model instance.


Create a new model by parsing and validating input data from keyword arguments.

Raises [`ValidationError`][pydantic_core.ValidationError] if the input data cannot be
validated to form a valid model.

<code>self</code> is explicitly positional-only to allow <code>self</code> as a field name.


    
#### Ancestors (in MRO)

* [pydantic.main.BaseModel](#pydantic.main.BaseModel)



    
#### Class variables


    
##### Variable `activity` {#processing.llm_extractor.ObservedEntity.activity}



Type: `str | None`



    
##### Variable `appearance` {#processing.llm_extractor.ObservedEntity.appearance}



Type: `str`



    
##### Variable `distinguishing_marks` {#processing.llm_extractor.ObservedEntity.distinguishing_marks}



Type: `str | None`



    
##### Variable `entity_category` {#processing.llm_extractor.ObservedEntity.entity_category}



Type: `str`



    
##### Variable `model_config` {#processing.llm_extractor.ObservedEntity.model_config}






    
##### Variable `short_label` {#processing.llm_extractor.ObservedEntity.short_label}



Type: `str`








    
# Module `storage` {#storage}

Persistence layer: SQLite database with embedding-based search.


    
## Sub-modules

* [storage.frame_index](#storage.frame_index)






    
# Module `storage.frame_index` {#storage.frame_index}

SQLite persistence layer with embedding-based search.

Manages 7 tables: frames, entities, observations, frame_embeddings,
interests, alerts, and baselines. Provides both keyword-based
(SQL LIKE) and semantic (cosine similarity on CLIP embeddings)
search capabilities.

Entity re-identification uses exact label matching. Centroid
embeddings for entities are updated via running average as new
sightings are recorded. Frame embeddings enable visual similarity
search across the entire patrol history.

All connections use ``check_same_thread=False`` for Streamlit
compatibility where the DB may be accessed from multiple threads.





    
## Classes


    
### Class `FrameIndex` {#storage.frame_index.FrameIndex}




>     class FrameIndex(
>         db_path: str = 'frames.db'
>     )










    
#### Methods


    
##### Method `add_interest` {#storage.frame_index.FrameIndex.add_interest}




>     def add_interest(
>         self,
>         description: str,
>         embedding: list,
>         conditions_json: str = None,
>         severity: str = 'MEDIUM'
>     ) ‑> int




    
##### Method `close` {#storage.frame_index.FrameIndex.close}




>     def close(
>         self
>     )




    
##### Method `create_entity` {#storage.frame_index.FrameIndex.create_entity}




>     def create_entity(
>         self,
>         short_label: str,
>         timestamp: datetime.datetime,
>         appearance: str = None,
>         embedding: list = None
>     ) ‑> int




    
##### Method `find_entity_by_embedding` {#storage.frame_index.FrameIndex.find_entity_by_embedding}




>     def find_entity_by_embedding(
>         self,
>         embedding: list,
>         threshold: float = 0.85
>     ) ‑> dict | None




    
##### Method `find_entity_by_label` {#storage.frame_index.FrameIndex.find_entity_by_label}




>     def find_entity_by_label(
>         self,
>         short_label: str
>     ) ‑> int | None




    
##### Method `get_active_interests` {#storage.frame_index.FrameIndex.get_active_interests}




>     def get_active_interests(
>         self
>     ) ‑> List[dict]




    
##### Method `get_all_alerts` {#storage.frame_index.FrameIndex.get_all_alerts}




>     def get_all_alerts(
>         self,
>         source: str = None,
>         severity: str = None
>     ) ‑> List[dict]




    
##### Method `get_all_entities` {#storage.frame_index.FrameIndex.get_all_entities}




>     def get_all_entities(
>         self
>     ) ‑> List[dict]




    
##### Method `get_anomalies` {#storage.frame_index.FrameIndex.get_anomalies}




>     def get_anomalies(
>         self,
>         location: str = None,
>         min_novelty: float = 0.5
>     ) ‑> List[dict]




    
##### Method `get_baselines` {#storage.frame_index.FrameIndex.get_baselines}




>     def get_baselines(
>         self
>     ) ‑> List[dict]




    
##### Method `get_entity_history` {#storage.frame_index.FrameIndex.get_entity_history}




>     def get_entity_history(
>         self,
>         entity_id: int
>     ) ‑> List[dict]




    
##### Method `get_schema` {#storage.frame_index.FrameIndex.get_schema}




>     def get_schema(
>         self
>     ) ‑> str




    
##### Method `get_summary` {#storage.frame_index.FrameIndex.get_summary}




>     def get_summary(
>         self
>     ) ‑> dict




    
##### Method `insert_alert` {#storage.frame_index.FrameIndex.insert_alert}




>     def insert_alert(
>         self,
>         frame_id: int,
>         source: str,
>         severity: str,
>         message: str,
>         timestamp: datetime.datetime,
>         source_ref: str = None,
>         reasoning: str = None
>     )




    
##### Method `insert_frame` {#storage.frame_index.FrameIndex.insert_frame}




>     def insert_frame(
>         self,
>         frame_id,
>         timestamp,
>         location,
>         vlm_description=None,
>         scene_summary=None,
>         drone_lat=None,
>         drone_lon=None,
>         altitude=None,
>         motion_score=None
>     )




    
##### Method `insert_frame_embedding` {#storage.frame_index.FrameIndex.insert_frame_embedding}




>     def insert_frame_embedding(
>         self,
>         frame_id: int,
>         embedding: list
>     )




    
##### Method `insert_observation` {#storage.frame_index.FrameIndex.insert_observation}




>     def insert_observation(
>         self,
>         frame_id: int,
>         entity_id: int,
>         short_label: str,
>         appearance: str = None,
>         activity: str = None,
>         distinguishing_marks: str = None,
>         confidence: float = None,
>         embedding: list = None
>     )




    
##### Method `list_interests` {#storage.frame_index.FrameIndex.list_interests}




>     def list_interests(
>         self
>     ) ‑> List[dict]




    
##### Method `query_by_location` {#storage.frame_index.FrameIndex.query_by_location}




>     def query_by_location(
>         self,
>         location: str
>     ) ‑> List[dict]




    
##### Method `query_observations` {#storage.frame_index.FrameIndex.query_observations}




>     def query_observations(
>         self,
>         label_substring: str
>     ) ‑> List[dict]




    
##### Method `raw_query` {#storage.frame_index.FrameIndex.raw_query}




>     def raw_query(
>         self,
>         sql: str,
>         params: tuple = ()
>     ) ‑> List[dict]




    
##### Method `search_by_similarity` {#storage.frame_index.FrameIndex.search_by_similarity}




>     def search_by_similarity(
>         self,
>         query_embedding: list,
>         top_k: int = 5
>     ) ‑> List[dict]




    
##### Method `update_entity_sighting` {#storage.frame_index.FrameIndex.update_entity_sighting}




>     def update_entity_sighting(
>         self,
>         entity_id: int,
>         timestamp: datetime.datetime,
>         embedding: list = None
>     )






    
# Module `vlm` {#vlm}

Vision Language Model services deployed on Modal GPU (Qwen2-VL + CLIP).


    
## Sub-modules

* [vlm.modal_blip](#vlm.modal_blip)






    
# Module `vlm.modal_blip` {#vlm.modal_blip}

Vision Language Model service on Modal GPU.

Deploys Qwen2-VL-7B (captioning) and CLIP ViT-L-14 (embeddings)
on an A100 GPU. Models load once via @modal.enter() and persist
across requests within the 300s scaledown window.

Deployment: modal deploy vlm/modal_blip.py




    
## Functions


    
### Function `get_text_embedding` {#vlm.modal_blip.get_text_embedding}




>     def get_text_embedding(
>         text: str
>     ) ‑> list




    
### Function `process_frame_full` {#vlm.modal_blip.process_frame_full}




>     def process_frame_full(
>         image_bytes: bytes
>     ) ‑> dict







    
# Module `agent` {#agent}

LangChain ReAct agent with 14 tools for interactive security analysis.


    
## Sub-modules

* [agent.langchain_agent](#agent.langchain_agent)






    
# Module `agent.langchain_agent` {#agent.langchain_agent}

LangChain ReAct agent for interactive security analysis.

Provides a conversational interface to the drone security system
with 14 tools covering observation queries, entity tracking,
alert management, semantic search, interest definition, retroactive
scanning, anomaly review, and custom SQL execution.

The agent uses GPT-4o-mini with a security-focused system prompt
that instructs it to try keyword search before semantic search,
and to proactively flag concerning patterns.

Chat history is maintained for multi-turn follow-up questions.




    
## Functions


    
### Function `create_agent` {#agent.langchain_agent.create_agent}




>     def create_agent(
>         openai_api_key: str = None
>     )




    
### Function `init_index` {#agent.langchain_agent.init_index}




>     def init_index(
>         db_path: str = 'frames.db'
>     )




    
### Function `init_vlm` {#agent.langchain_agent.init_vlm}




>     def init_vlm()





    
## Classes


    
### Class `SecurityAgent` {#agent.langchain_agent.SecurityAgent}




>     class SecurityAgent(
>         db_path: str = 'frames.db',
>         openai_api_key: str = None,
>         enable_vlm: bool = False
>     )










    
#### Methods


    
##### Method `ask` {#agent.langchain_agent.SecurityAgent.ask}




>     def ask(
>         self,
>         question: str
>     ) ‑> str




    
##### Method `reset_history` {#agent.langchain_agent.SecurityAgent.reset_history}




>     def reset_history(
>         self
>     )





-----
Generated by *pdoc* 0.11.6 (<https://pdoc3.github.io>).
