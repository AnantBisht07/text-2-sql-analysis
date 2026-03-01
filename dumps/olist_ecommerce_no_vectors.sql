--
-- PostgreSQL database dump
--

\restrict qCMdQkjxUHfo1ngr9s8x3dp8LQDCbthXuoB7ekd6Mo65W6F9z5dC55cTC1h0OPS

-- Dumped from database version 18.1 (Debian 18.1-1.pgdg12+2)
-- Dumped by pg_dump version 18.1 (Debian 18.1-1.pgdg12+2)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

DROP INDEX olist_ecommerce.idx_olist_ecommerce_knowledge_name;
DROP INDEX olist_ecommerce.idx_olist_ecommerce_knowledge_id;
DROP INDEX olist_ecommerce.idx_olist_ecommerce_knowledge_content_id;
DROP INDEX olist_ecommerce.idx_olist_ecommerce_knowledge_content_hash;
ALTER TABLE ONLY olist_ecommerce.olist_ecommerce_knowledge DROP CONSTRAINT olist_ecommerce_knowledge_pkey;
DROP TABLE olist_ecommerce.olist_ecommerce_knowledge;
DROP SCHEMA olist_ecommerce;
--
-- Name: olist_ecommerce; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA olist_ecommerce;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: olist_ecommerce_knowledge; Type: TABLE; Schema: olist_ecommerce; Owner: -
--

CREATE TABLE olist_ecommerce.olist_ecommerce_knowledge (
    id character varying NOT NULL,
    name character varying,
    meta_data jsonb DEFAULT '{}'::jsonb,
    filters jsonb DEFAULT '{}'::jsonb,
    content text,
    usage jsonb,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone,
    content_hash character varying,
    content_id character varying
);


--
-- Data for Name: olist_ecommerce_knowledge; Type: TABLE DATA; Schema: olist_ecommerce; Owner: -
--

COPY olist_ecommerce.olist_ecommerce_knowledge (id, name, meta_data, filters, content, embedding, usage, created_at, updated_at, content_hash, content_id) FROM stdin;
\.


--
-- Name: olist_ecommerce_knowledge olist_ecommerce_knowledge_pkey; Type: CONSTRAINT; Schema: olist_ecommerce; Owner: -
--

ALTER TABLE ONLY olist_ecommerce.olist_ecommerce_knowledge
    ADD CONSTRAINT olist_ecommerce_knowledge_pkey PRIMARY KEY (id);


--
-- Name: idx_olist_ecommerce_knowledge_content_hash; Type: INDEX; Schema: olist_ecommerce; Owner: -
--

CREATE INDEX idx_olist_ecommerce_knowledge_content_hash ON olist_ecommerce.olist_ecommerce_knowledge USING btree (content_hash);


--
-- Name: idx_olist_ecommerce_knowledge_content_id; Type: INDEX; Schema: olist_ecommerce; Owner: -
--

CREATE INDEX idx_olist_ecommerce_knowledge_content_id ON olist_ecommerce.olist_ecommerce_knowledge USING btree (content_id);


--
-- Name: idx_olist_ecommerce_knowledge_id; Type: INDEX; Schema: olist_ecommerce; Owner: -
--

CREATE INDEX idx_olist_ecommerce_knowledge_id ON olist_ecommerce.olist_ecommerce_knowledge USING btree (id);


--
-- Name: idx_olist_ecommerce_knowledge_name; Type: INDEX; Schema: olist_ecommerce; Owner: -
--

CREATE INDEX idx_olist_ecommerce_knowledge_name ON olist_ecommerce.olist_ecommerce_knowledge USING btree (name);


--
-- PostgreSQL database dump complete
--

\unrestrict qCMdQkjxUHfo1ngr9s8x3dp8LQDCbthXuoB7ekd6Mo65W6F9z5dC55cTC1h0OPS

