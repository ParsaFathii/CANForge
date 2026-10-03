/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import com.canforge.app.data.BusesResponse
import com.canforge.app.data.BusInfo
import com.canforge.app.data.CanRepository
import com.canforge.app.data.ConfigResponse
import com.canforge.app.data.DecodeResponse
import com.canforge.app.data.DEFAULT_BASE_URL
import com.canforge.app.data.DiagnosticsClearResponse
import com.canforge.app.data.DiagnosticsReadResponse
import com.canforge.app.data.Direction
import com.canforge.app.data.EcuInfo
import com.canforge.app.data.EngineInfo
import com.canforge.app.data.ExportResponse
import com.canforge.app.data.Frame
import com.canforge.app.data.FrameFlags
import com.canforge.app.data.FramesResponse
import com.canforge.app.data.HealthResponse
import com.canforge.app.data.InjectFrameResponse
import com.canforge.app.data.LogsResponse
import com.canforge.app.data.ReplayStartResponse
import com.canforge.app.data.ReplayStatus
import com.canforge.app.data.SignalDatabase
import com.canforge.app.data.SimulationStartResponse
import com.canforge.app.data.SimulationStopResponse
import com.canforge.app.data.SimulationSummary
import com.canforge.app.data.Statistics
import com.canforge.app.data.api.CanEvent
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.api.DiagnosticsService
import com.canforge.app.data.api.ReplayAction
import com.canforge.app.data.api.ReplaySource
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.io.IOException

/**
 * Test fake covering the whole [CanRepository] interface. Results are
 * configurable per test; calls are recorded for assertions.
 */
class FakeCanRepository : CanRepository {

    val eventFlow = MutableSharedFlow<CanEvent>(extraBufferCapacity = 256)

    override val events: Flow<CanEvent> = eventFlow
    override val connectionState = MutableStateFlow(ConnectionState.DISCONNECTED)
    override val baseUrl = MutableStateFlow(DEFAULT_BASE_URL)

    var connectCalls = 0
        private set
    var startCalls = 0
        private set
    var stopCalls = 0
        private set
    var lastStartPreset: String? = null
        private set
    var lastSetUrl: String? = null
        private set
    var lastFramesQuery: Triple<Int, Long?, Direction?>? = null
        private set

    var healthResult: Result<HealthResponse> = Result.success(
        HealthResponse(
            status = "ok",
            version = "1.0.0",
            engine = EngineInfo(mode = "native"),
            uptimeS = 12.3
        )
    )
    var busesResult: Result<BusesResponse> = Result.success(
        BusesResponse(
            buses = listOf(
                BusInfo(
                    name = "sim_bus_1",
                    bitrate = 500000L,
                    ecuCount = 4,
                    frameCount = 1234L,
                    status = "running"
                )
            )
        )
    )
    var ecusResult: Result<List<EcuInfo>> = Result.success(
        listOf(
            EcuInfo(
                name = "EngineECU",
                bus = "sim_bus_1",
                baseCanId = "0x100",
                txCount = 10L,
                rxCount = 0L,
                status = "online"
            )
        )
    )
    var framesResult: Result<FramesResponse> =
        Result.success(FramesResponse(frames = emptyList(), total = 0, returned = 0))
    var statisticsResult: Result<Statistics> = Result.success(
        Statistics(
            totalFrames = 1234L,
            framesPerSecond = 98.7,
            bytesPerSecond = 987.0,
            busUtilizationPct = 0.16,
            errorFrames = 0L,
            activeEcuCount = 4,
            uptimeS = 12.5
        )
    )
    var startResult: Result<SimulationStartResponse> = Result.success(
        SimulationStartResponse(
            started = true,
            sessionId = "6f9619ff-8b86-d011-b42d-00c04fc964ff",
            preset = "demo_vehicle",
            engineMode = "native"
        )
    )
    var stopResult: Result<SimulationStopResponse> = Result.success(
        SimulationStopResponse(
            stopped = true,
            summary = SimulationSummary(
                durationS = 10.0,
                totalFrames = 987L,
                avgFramesPerSecond = 98.7
            )
        )
    )

    override fun connect() {
        connectCalls++
    }

    override fun disconnect() = Unit

    override suspend fun setBaseUrl(url: String) {
        lastSetUrl = url
        baseUrl.value = url
    }

    override suspend fun health(): Result<HealthResponse> = healthResult

    override suspend fun buses(): Result<BusesResponse> = busesResult

    override suspend fun ecus(): Result<List<EcuInfo>> = ecusResult

    override suspend fun frames(
        limit: Int,
        canId: Long?,
        direction: Direction?
    ): Result<FramesResponse> {
        lastFramesQuery = Triple(limit, canId, direction)
        return framesResult
    }

    override suspend fun injectFrame(
        bus: String,
        canId: Long,
        dlc: Int,
        data: List<Int>,
        extended: Boolean,
        direction: Direction
    ): Result<InjectFrameResponse> =
        Result.success(InjectFrameResponse(accepted = true, frame = null))

    override suspend fun signalDatabase(): Result<SignalDatabase> =
        Result.success(SignalDatabase(namespace = "CANForgeDemoVehicle"))

    override suspend fun decode(canId: Long, data: List<Int>): Result<DecodeResponse> =
        Result.success(DecodeResponse(message = "EngineStatus"))

    override suspend fun statistics(): Result<Statistics> = statisticsResult

    override suspend fun logs(): Result<LogsResponse> = Result.success(LogsResponse())

    override suspend fun exportLogs(format: String, session: String): Result<ExportResponse> =
        Result.success(ExportResponse(format = format, filename = "f", content = ""))

    override suspend fun startSimulation(preset: String?): Result<SimulationStartResponse> {
        startCalls++
        lastStartPreset = preset
        return startResult
    }

    override suspend fun stopSimulation(): Result<SimulationStopResponse> {
        stopCalls++
        return stopResult
    }

    override suspend fun replay(source: ReplaySource, speed: Double): Result<ReplayStartResponse> =
        Result.success(ReplayStartResponse(started = true, frameCount = 500L, speed = speed))

    override suspend fun replayControl(action: ReplayAction, speed: Double?): Result<ReplayStatus> =
        Result.success(ReplayStatus(ok = true, state = "paused"))

    override suspend fun diagnosticsRead(
        ecu: String,
        service: DiagnosticsService,
        did: String?
    ): Result<DiagnosticsReadResponse> =
        Result.success(DiagnosticsReadResponse(ecu = ecu, service = "identify"))

    override suspend fun diagnosticsClear(ecu: String): Result<DiagnosticsClearResponse> =
        Result.success(DiagnosticsClearResponse(ecu = ecu, cleared = 2, remaining = 0))

    override suspend fun config(): Result<ConfigResponse> = Result.success(ConfigResponse())
}

/** Replaces Dispatchers.Main with a test dispatcher for viewModelScope. */
@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = UnconfinedTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}

/** Builds a synthetic frame; ids double as a chronology marker. */
internal fun testFrame(
    canId: Long,
    direction: Direction = Direction.TX,
    timestamp: Double = 1_000_000.0 + canId
): Frame = Frame(
    canId = canId,
    canIdHex = "0x" + canId.toString(16).uppercase(),
    extended = false,
    dlc = 8,
    data = List(8) { 0 },
    dataHex = "00 00 00 00 00 00 00 00",
    timestamp = timestamp,
    channel = 0,
    direction = direction,
    flags = FrameFlags()
)

class DashboardViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `initial refresh loads statistics buses and health`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        val state = viewModel.uiState.value
        assertFalse(state.loading)
        assertEquals(1234L, state.stats?.totalFrames)
        assertEquals(98.7, state.stats?.framesPerSecond ?: 0.0, 1e-9)
        assertEquals(1, state.buses.size)
        assertEquals("sim_bus_1", state.buses[0].name)
        assertEquals("native", state.engineMode)
        assertEquals(1, fake.connectCalls)
    }

    @Test
    fun `failed refresh surfaces an error but keeps stale data`() = runTest {
        val fake = FakeCanRepository()
        fake.statisticsResult = Result.failure(IOException("backend down"))
        fake.busesResult = Result.failure(IOException("backend down"))
        val viewModel = DashboardViewModel(fake)
        val state = viewModel.uiState.value
        assertFalse(state.loading)
        assertNotNull(state.error)
        assertNull(state.stats)
        assertEquals(1, fake.connectCalls)
    }

    @Test
    fun `connection state maps to ui flags`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        assertFalse(viewModel.uiState.value.connected)
        assertFalse(viewModel.uiState.value.connecting)

        fake.connectionState.value = ConnectionState.CONNECTED
        assertTrue(viewModel.uiState.value.connected)

        fake.connectionState.value = ConnectionState.CONNECTING
        assertTrue(viewModel.uiState.value.connecting)
        assertFalse(viewModel.uiState.value.connected)

        fake.connectionState.value = ConnectionState.DISCONNECTED
        assertFalse(viewModel.uiState.value.connected)
        assertFalse(viewModel.uiState.value.connecting)
    }

    @Test
    fun `statistics event updates kpis`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.StatisticsUpdate(
                Statistics(totalFrames = 555L, framesPerSecond = 42.5)
            )
        )
        assertEquals(555L, viewModel.uiState.value.stats?.totalFrames)
        assertEquals(42.5, viewModel.uiState.value.stats?.framesPerSecond ?: 0.0, 1e-9)
    }

    @Test
    fun `frame batches keep the newest frames`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.FramesBatch((1L..10L).map { testFrame(it) })
        )
        val recent = viewModel.uiState.value.recentFrames
        assertEquals(RECENT_FRAME_LIMIT, recent.size)
        assertEquals(10L, recent.first().canId)
        assertEquals(3L, recent.last().canId)
    }

    @Test
    fun `server status event updates engine mode and simulation flag`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.ServerStatus(
                connected = true,
                engineMode = "fallback",
                simulationRunning = true
            )
        )
        assertEquals("fallback", viewModel.uiState.value.engineMode)
        assertEquals(true, viewModel.uiState.value.simulationRunning)
    }

    @Test
    fun `start simulation calls repository and updates state`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        viewModel.startSimulation()
        assertEquals(1, fake.startCalls)
        assertNull(fake.lastStartPreset)
        assertEquals(true, viewModel.uiState.value.simulationRunning)
        assertNotNull(viewModel.uiState.value.notice)
        assertNull(viewModel.uiState.value.error)
    }

    @Test
    fun `failed start surfaces error`() = runTest {
        val fake = FakeCanRepository()
        fake.startResult = Result.failure(IOException("backend down"))
        val viewModel = DashboardViewModel(fake)
        viewModel.startSimulation()
        assertEquals(1, fake.startCalls)
        assertNotNull(viewModel.uiState.value.error)
        assertNull(viewModel.uiState.value.notice)
    }

    @Test
    fun `stop simulation calls repository and updates state`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = DashboardViewModel(fake)
        viewModel.stopSimulation()
        assertEquals(1, fake.stopCalls)
        assertEquals(false, viewModel.uiState.value.simulationRunning)
        assertNotNull(viewModel.uiState.value.notice)
    }

    @Test
    fun `consume notice and dismiss error clear the banners`() = runTest {
        val fake = FakeCanRepository()
        fake.startResult = Result.failure(IOException("backend down"))
        val viewModel = DashboardViewModel(fake)
        viewModel.startSimulation()
        assertNotNull(viewModel.uiState.value.error)
        viewModel.dismissError()
        assertNull(viewModel.uiState.value.error)

        viewModel.consumeNotice()
        assertNull(viewModel.uiState.value.notice)
    }
}
